from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.db.models import Event, Match, TeamEvent, TeamYear, Year
from src.ftcscout.breakdown import (
    HAS_RP,
    HAS_RP3,
    get_score_from_breakdown,
    post_process_attrib,
    post_process_breakdown,
)
from src.models.epa.constants import ELIM_WEIGHT, MEAN_REVERSION
from src.models.epa.init import get_init_epa
from src.models.epa.math import EPARating
from src.models.template import Model
from src.models.types import AlliancePred, Attribution, MatchPred
from src.types.enums import MatchWinner
from src.utils.utils import r


class EPA(Model):
    k: float

    @staticmethod
    def k_func(year: int) -> float:
        return -5 / 8 if year >= 2008 else -5 / 12

    @staticmethod
    def margin_func(year: int, x: int) -> float:
        return 0

    @staticmethod
    def percent_func(year: int, x: int) -> float:
        prev = min(0.5, max(0.3, 0.5 - 0.2 / 6 * (x - 6)))
        return 2 / 3 * prev

    def start_season(
        self,
        year: Year,
        all_team_years: Dict[int, Dict[int, TeamYear]],
        team_years: Dict[str, TeamYear],
    ) -> None:
        super().start_season(year, all_team_years, team_years)
        self.k = EPA.k_func(self.year_num)

        self.epas: Dict[int, EPARating] = defaultdict(
            lambda: get_init_epa(year, None, None, MEAN_REVERSION)
        )
        self.counts: Dict[int, int] = defaultdict(int)

        for team_year in team_years.values():
            num = team_year.team

            past_team_years: List[TeamYear] = []
            for past_year in range(self.year_num - 1, self.year_num - 5, -1):
                past_team_year = all_team_years.get(past_year, {}).get(num, None)
                if past_team_year is not None:
                    past_team_years.append(past_team_year)

            past_team_year_1 = past_team_years[0] if len(past_team_years) > 0 else None
            past_team_year_2 = past_team_years[1] if len(past_team_years) > 1 else None

            rating = get_init_epa(
                year, past_team_year_1, past_team_year_2, MEAN_REVERSION
            )

            self.epas[num] = rating
            team_year.epa_start = r(rating.mean[0], 2)
            # Records TeamYear EPA stats if no matches played yet
            self.post_record_team(num, None, team_year)

    def predict_match(
        self, match: Match, event: Event
    ) -> Tuple[float, AlliancePred, AlliancePred]:
        year, key, elim = self.year_num, match.key, match.elim
        # week = event.week
        # event_type = event.type

        rp_1s: List[float] = []
        rp_2s: List[float] = []
        rp_3s: List[float] = []

        breakdowns: List[Any] = []

        red_teams = match.get_red()[: self.num_teams]
        blue_teams = match.get_blue()[: self.num_teams]
        for teams, opp_teams in [(red_teams, blue_teams), (blue_teams, red_teams)]:
            pred_mean = np.array([self.epas[t].mean for t in teams]).sum(axis=0)
            opp_pred_mean = np.array([self.epas[t].mean for t in opp_teams]).sum(axis=0)

            pred_mean = post_process_breakdown(year, key, pred_mean, opp_pred_mean)

            rp_1, rp_2, rp_3 = 0.0, 0.0, 0.0
            if HAS_RP.get(year, False):
                rp_1 = float(pred_mean[4])
                rp_2 = float(pred_mean[5])
                if HAS_RP3.get(year, False):
                    rp_3 = float(pred_mean[6])

            rp_1s.append(rp_1)
            rp_2s.append(rp_2)
            rp_3s.append(rp_3)

            breakdowns.append(pred_mean)

        red_score = get_score_from_breakdown(
            year, key, breakdowns[0], breakdowns[1], rp_1s[0], rp_2s[0], rp_3s[0], elim
        )

        blue_score = get_score_from_breakdown(
            year, key, breakdowns[1], breakdowns[0], rp_1s[1], rp_2s[1], rp_3s[1], elim
        )

        score_sd = self.year_obj.score_sd or 1.0
        norm_diff = (red_score - blue_score) / score_sd
        win_prob = 1 / (1 + 10 ** (self.k * norm_diff))

        foul_rate = self.year_obj.get_foul_rate()
        red_score_with_fouls = red_score * (1 + foul_rate)
        blue_score_with_fouls = blue_score * (1 + foul_rate)
        red_pred = AlliancePred(
            red_score_with_fouls, breakdowns[0], rp_1s[0], rp_2s[0], rp_3s[0]
        )
        blue_pred = AlliancePred(
            blue_score_with_fouls, breakdowns[1], rp_1s[1], rp_2s[1], rp_3s[1]
        )

        return win_prob, red_pred, blue_pred

    def attribute_match(
        self,
        match: Match,
        red_pred: AlliancePred,
        blue_pred: AlliancePred,
    ) -> Dict[int, Attribution]:
        out: Dict[int, Attribution] = {}

        red_bd, blue_bd = match.get_breakdowns()
        red_teams = match.get_red()[: self.num_teams]
        blue_teams = match.get_blue()[: self.num_teams]
        for teams, bd, pred_bd, opp_bd, opp_pred_bd in [
            (red_teams, red_bd, red_pred.breakdown, blue_bd, blue_pred.breakdown),
            (blue_teams, blue_bd, blue_pred.breakdown, red_bd, red_pred.breakdown),
        ]:
            my_err = bd - pred_bd
            opp_err = opp_bd - opp_pred_bd
            for t in teams:
                margin = EPA.margin_func(self.year_num, self.counts[t])
                err = (my_err - margin * opp_err) / (1 + margin)
                attrib = post_process_attrib(
                    self.year_num, self.epas[t].mean, err / self.num_teams, match.elim
                )
                out[t] = Attribution(attrib)

        return out

    def update_team(self, team: int, attrib: Attribution, match: Match) -> None:
        weight = ELIM_WEIGHT if match.elim else 1
        percent = EPA.percent_func(self.year_num, self.counts[team])
        self.epas[team].add_obs(attrib.epa, percent, weight)
        if not match.elim:
            self.counts[team] += 1

    def _epa_fields(self, team: int) -> Dict[str, Any]:
        mean = self.epas[team].mean
        result: Dict[str, Any] = {
            "epa": float(np.round(mean[0], 2)),
            "auto_epa": float(np.round(mean[1], 2)),
            "teleop_epa": float(np.round(mean[2], 2)),
            "endgame_epa": float(np.round(mean[3], 2)),
            "tiebreaker_epa": float(np.round(mean[7], 2)),
        }
        if HAS_RP.get(self.year_num, False):
            result["rp_1_epa"] = round(float(mean[4]), 4)
            result["rp_2_epa"] = round(float(mean[5]), 4)
            if HAS_RP3.get(self.year_num, False):
                result["rp_3_epa"] = round(float(mean[6]), 4)
        for i in range(0, 10):
            result[f"comp_{i}_epa"] = float(np.round(mean[i + 8], 2))
        return result

    def pre_record_team(self, team: int, te: TeamEvent, ty: TeamYear) -> Dict[str, Any]:
        return self._epa_fields(team)

    def post_record_team(
        self,
        team: int,
        te: Optional[TeamEvent],
        ty: Optional[TeamYear],
    ) -> Dict[str, Any]:
        result = self._epa_fields(team)
        for target in (te, ty):
            if target is not None:
                for key, value in result.items():
                    setattr(target, key, value)
        return result

    def record_match(self, match: Match, match_pred: MatchPred) -> None:
        match.epa_win_prob = r(match_pred.win_prob, 4)
        match.epa_winner = (
            MatchWinner.RED if match_pred.win_prob >= 0.5 else MatchWinner.BLUE
        )

        match.epa_red_score_pred = r(match_pred.red_score, 2)
        match.epa_blue_score_pred = r(match_pred.blue_score, 2)

        if HAS_RP.get(self.year_num, False):
            match.epa_red_rp_1_pred = r(match_pred.red_rp_1 or 0, 4)
            match.epa_blue_rp_1_pred = r(match_pred.blue_rp_1 or 0, 4)
            match.epa_red_rp_2_pred = r(match_pred.red_rp_2 or 0, 4)
            match.epa_blue_rp_2_pred = r(match_pred.blue_rp_2 or 0, 4)
            if HAS_RP3.get(self.year_num, False):
                match.epa_red_rp_3_pred = r(match_pred.red_rp_3 or 0, 4)
                match.epa_blue_rp_3_pred = r(match_pred.blue_rp_3 or 0, 4)
