import os
import sys
import unittest
from datetime import date
from typing import Dict, cast
from unittest.mock import patch

from sqlalchemy import String

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.evaluate_ftc_epa import _evaluation_rows, _metrics  # noqa: E402
from src.data import avg, ftc  # noqa: E402
from src.data.epa import agg  # noqa: E402
from src.data.ftc import _event_week, match_to_obj  # noqa: E402
from src.data.utils import create_objs  # noqa: E402
from src.db.models import Event, Match, TeamEvent, TeamYear, Year  # noqa: E402
from src.db.models.event import EventORM  # noqa: E402
from src.db.models.match import MatchORM  # noqa: E402
from src.db.models.team_event import TeamEventORM  # noqa: E402
from src.db.models.team_year import TeamYearORM  # noqa: E402
from src.ftcscout.breakdown import all_keys, key_to_name, score_from_raw  # noqa: E402
from src.ftcscout.clean_data import clean_match_scores  # noqa: E402
from src.ftcscout.constants import season_label  # noqa: E402
from src.ftcscout.types import FtcMatch  # noqa: E402
from src.models.epa.main import EPA  # noqa: E402
from src.types.enums import CompLevel, MatchStatus, MatchWinner  # noqa: E402

RED_2025 = {
    "season": 2025,
    "alliance": "Red",
    "autoLeavePoints": 6,
    "autoArtifactPoints": 12,
    "autoPatternPoints": 0,
    "dcBasePoints": 10,
    "dcArtifactPoints": 51,
    "dcPatternPoints": 6,
    "dcDepotPoints": 0,
    "movementRP": True,
    "goalRP": False,
    "patternRP": False,
    "autoPoints": 18,
    "dcPoints": 67,
    "minorFouls": 1,
    "majorFouls": 0,
    "minorsByOpp": 0,
    "majorsByOpp": 0,
    "penaltyPointsByOpp": 0,
    "totalPointsNp": 85,
    "totalPoints": 85,
}

TEAMS_2025 = [
    {
        "team": 101,
        "alliance": "Red",
        "station": "One",
        "surrogate": False,
        "no_show": False,
        "dq": False,
        "on_field": True,
    },
    {
        "team": 102,
        "alliance": "Red",
        "station": "Two",
        "surrogate": False,
        "no_show": False,
        "dq": False,
        "on_field": True,
    },
    {
        "team": 201,
        "alliance": "Blue",
        "station": "One",
        "surrogate": False,
        "no_show": False,
        "dq": False,
        "on_field": True,
    },
    {
        "team": 202,
        "alliance": "Blue",
        "station": "Two",
        "surrogate": False,
        "no_show": False,
        "dq": False,
        "on_field": True,
    },
]


class FtcPipelineTest(unittest.TestCase):
    def test_event_week_uses_monday_anchor_and_reserves_champs_week(self) -> None:
        monday = date(2024, 9, 23)
        self.assertEqual(_event_week(date(2024, 9, 29), monday, False), 1)
        self.assertEqual(_event_week(date(2024, 9, 30), monday, False), 2)
        self.assertEqual(_event_week(date(2024, 9, 23), monday, True), 8)

    def test_winner_metrics_exclude_ties_from_accuracy_only(self) -> None:
        result = _metrics(
            [
                {"prob": 0.8, "actual": 1.0},
                {"prob": 0.2, "actual": 0.0},
                {"prob": 0.7, "actual": 0.5},
            ]
        )
        self.assertEqual(result["decisive_n"], 2)
        self.assertEqual(result["ties"], 1)
        self.assertEqual(result["accuracy"], 1.0)
        self.assertAlmostEqual(result["brier"], 0.04)

    def test_evaluation_omits_calibration_event_and_counts_missing_predictions(
        self,
    ) -> None:
        calibration = self._match("a", 1, 100, 50)
        calibration.week = 1
        calibration.epa_win_prob = 0.9
        missing = self._match("b", 1, 40, 80)
        missing.week = 2
        missing.epa_win_prob = None
        evaluated = self._match("b", 3, 40, 80)
        evaluated.week = 2
        evaluated.epa_win_prob = 0.2

        calibration_event, calibration_count, missing_count, rows = _evaluation_rows(
            [calibration, missing, evaluated]
        )
        self.assertEqual(calibration_event, "a")
        self.assertEqual(calibration_count, 1)
        self.assertEqual(missing_count, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["actual"], 0.0)

    def test_season_label(self) -> None:
        self.assertEqual(season_label(2025), "2025-2026")
        self.assertEqual(season_label(2026), "2026-2027")

    def test_score_normalization(self) -> None:
        score = score_from_raw(2025, RED_2025)
        self.assertEqual(score["total"], 85)
        self.assertEqual(score["no_foul"], 85)
        self.assertEqual(score["auto"], 18)
        self.assertEqual(score["teleop"], 67)
        self.assertIsNone(score["endgame"])
        self.assertEqual(score["comps"][0], 6)

        cleaned = clean_match_scores(
            {"season": 2025, "red": RED_2025, "blue": RED_2025}
        )
        self.assertEqual(cleaned["blue"]["comps"][4], 51)

        # 2023 exposes pixel counts for these two components, not points.
        score_2023 = score_from_raw(
            2023,
            {
                "dcBackdrop": 1,
                "dcBackstage": 4,
                "egPoints": 10,
                "totalPointsNp": 22,
                "totalPoints": 22,
            },
        )
        self.assertEqual(score_2023["comps"][4], 3)
        self.assertEqual(score_2023["comps"][5], 4)
        self.assertEqual(score_2023["endgame"], 10)

        score_2026 = score_from_raw(
            2026,
            {
                "totalPoints": 65,
                "totalPointsNp": 65,
                "autoPoints": 23,
                "dcPoints": 42,
                "autoLeavePoints": 3,
                "autoParkPoints": 0,
                "autoHivePoints": 20,
                "dcHivePoints": 30,
                "dcFlowerPoints": 0,
                "dcGardenPoints": 2,
                "dcParkPoints": 10,
                "swarmRp": False,
                "pollinator1Rp": False,
                "pollinator2Rp": False,
            },
        )
        self.assertEqual(score_2026["comps"], [3, 0, 20, 30, 0, 2, 10])
        self.assertFalse(score_2026["rp_1"])

    def test_vector_layout(self) -> None:
        self.assertEqual(len(all_keys[2025]), 18)
        self.assertEqual(all_keys[2025][0], "no_foul_points")
        self.assertEqual(all_keys[2025][4:7], ["rp_1", "rp_2", "rp_3"])
        self.assertEqual(all_keys[2024][4:7], ["empty"] * 3)
        self.assertEqual(len(all_keys[2026]), 18)
        self.assertEqual(all_keys[2026][4:7], ["rp_1", "rp_2", "rp_3"])
        self.assertIn("comp_0", key_to_name[2025])
        self.assertEqual(key_to_name[2026]["rp_1"], "swarm_rp")

    def test_agg_handles_missing_rp_components(self) -> None:
        year = Year(year=2022, score_mean=100.0, score_sd=10.0)
        ty = TeamYear(year=2022, team=1, epa_start=50.0)  # type: ignore
        objs = (year, {"1_2022": ty}, {}, {}, {}, {})
        agg.process_year(objs)
        self.assertEqual(year.auto_epa_99p, 0)
        self.assertEqual(year.rp_1_epa_99p, 0)

    def test_unitless_epa_uses_two_team_alliances(self) -> None:
        from src.models.epa.unitless import epa_to_unitless_epa

        # 100 points per team vs a 100-point alliance mean -> z = 5.
        self.assertAlmostEqual(epa_to_unitless_epa(100.0, 100.0, 10.0), 2750.0)

    def test_match_normalization(self) -> None:
        raw = {
            "season": 2025,
            "event": "AEDUS1",
            "id": 1,
            "has_been_played": True,
            "tournament_level": "Quals",
            "series": 0,
            "start_time": "2026-04-12T13:30:00.000Z",
            "teams": TEAMS_2025,
            "scores": {"season": 2025, "red": RED_2025, "blue": RED_2025},
        }
        match = match_to_obj(cast(FtcMatch, raw), 2025, "AEDUS1", 0, 0)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.event, "2025AEDUS1")
        self.assertEqual(match.get_red(), [101, 102])
        self.assertEqual(match.get_blue(), [201, 202])
        self.assertEqual(match.red_comp_0, 6)
        self.assertEqual(match.winner, MatchWinner.TIE)

    def test_upcoming_match_has_no_scores(self) -> None:
        raw = {
            "season": 2025,
            "event": "AEDUS1",
            "id": 2,
            "has_been_played": False,
            "tournament_level": "Quals",
            "series": 0,
            "start_time": None,
            "teams": TEAMS_2025,
            "scores": None,
        }
        match = match_to_obj(cast(FtcMatch, raw), 2025, "AEDUS1", 0, 0)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.status, MatchStatus.UPCOMING)
        self.assertIsNone(match.red_comp_0)

    def test_avg_uses_week_one_when_season_is_small(self) -> None:
        year = Year(year=2025)
        matches = [
            self._match("a", 1, 80, 60),
            self._match("a", 2, 100, 40),
            self._match("b", 1, 500, 500),
        ]
        matches[-1].week = 2
        avg.process_year(year, matches)
        self.assertAlmostEqual(year.score_mean or 0, 70.0)

    def test_calibration_adds_early_weeks_until_100_alliance_scores(self) -> None:
        matches = (
            [self._match("w1", 1, 10, 20)]
            + [self._match("w2", i + 2, 30, 40) for i in range(49)]
            + [self._match("w3", 100, 500, 500)]
        )
        for match in matches[1:50]:
            match.week = 2
        matches[-1].week = 3

        calibration = avg.get_calibration_matches(matches)

        self.assertEqual(len(calibration), 50)
        self.assertNotIn(matches[-1], calibration)

    def test_match_to_obj_skips_missing_team(self) -> None:
        raw = {
            "season": 2025,
            "event": "AEDUS1",
            "id": 3,
            "has_been_played": True,
            "tournament_level": "Quals",
            "series": 0,
            "start_time": None,
            "teams": TEAMS_2025[:3],
            "scores": {"season": 2025, "red": RED_2025, "blue": RED_2025},
        }
        self.assertIsNone(match_to_obj(cast(FtcMatch, raw), 2025, "AEDUS1", 0, 0))

    def test_completed_match_without_both_scores_is_skipped(self) -> None:
        raw = {
            "season": 2025,
            "event": "AEDUS1",
            "id": 4,
            "has_been_played": True,
            "tournament_level": "Quals",
            "series": 0,
            "start_time": None,
            "teams": TEAMS_2025,
            "scores": {"season": 2025, "red": RED_2025, "blue": {}},
        }
        self.assertIsNone(match_to_obj(cast(FtcMatch, raw), 2025, "AEDUS1", 0, 0))

    def test_event_keys_fit_ftc_codes(self) -> None:
        self.assertEqual(cast(String, EventORM.__table__.c.key.type).length, 40)
        self.assertEqual(cast(String, MatchORM.__table__.c.key.type).length, 40)
        self.assertEqual(cast(String, MatchORM.__table__.c.event.type).length, 40)
        self.assertEqual(cast(String, TeamEventORM.__table__.c.event.type).length, 40)
        self.assertEqual(
            cast(String, TeamYearORM.__table__.c.next_event_key.type).length, 40
        )

    def test_epa_replay_uniform_attribution(self) -> None:
        year = Year(
            year=2025,
            score_mean=100.0,
            score_sd=30.0,
            no_foul_mean=100.0,
            auto_mean=30.0,
            teleop_mean=70.0,
        )
        team_years_str: Dict[str, TeamYear] = {
            f"{t}_2025": TeamYear(  # type: ignore
                year=2025, team=t, name=str(t), norm_epa=None, epa_start=0
            )
            for t in (101, 102, 201, 202)
        }
        team_years = {
            t: ty for t, ty in zip((101, 102, 201, 202), team_years_str.values())
        }
        model = EPA()
        model.start_season(year, {}, team_years_str)

        match = self._match("2025e", 1, 120, 60)
        match.year = 2025
        match.red_1, match.red_2 = 101, 102
        match.blue_1, match.blue_2 = 201, 202
        match.red_dq = match.blue_dq = ""
        match.red_surrogate = match.blue_surrogate = ""
        match.red_no_foul, match.blue_no_foul = 120, 60
        match.red_auto, match.blue_auto = 40, 20
        match.red_teleop, match.blue_teleop = 80, 40
        for i in range(10):
            setattr(match, f"red_comp_{i}", 0)
            setattr(match, f"blue_comp_{i}", 0)

        event = Event(key="2025e", year=2025, name="e", time=1)  # type: ignore
        team_events = {
            t: TeamEvent(team=t, event="2025e", year=2025)  # type: ignore
            for t in (101, 102, 201, 202)
        }
        model.process_match(match, event, team_events, team_years)

        self.assertIsNotNone(match.epa_win_prob)
        self.assertEqual(len(match.pre_epas or {}), 4)
        self.assertEqual(len(match.epas or {}), 4)
        self.assertAlmostEqual(
            float(model.epas[101].mean[0]), float(model.epas[102].mean[0]), places=6
        )
        self.assertAlmostEqual(
            float(model.epas[201].mean[0]), float(model.epas[202].mean[0]), places=6
        )
        self.assertGreater(
            float(model.epas[101].mean[0]), float(model.epas[201].mean[0])
        )

    def test_process_year_builds_linked_objects(self) -> None:
        event = {
            "season": 2025,
            "code": "AEDUS1",
            "division_code": None,
            "name": "Test Event",
            "remote": False,
            "hybrid": False,
            "published": True,
            "type": "Qualifier",
            "region_code": "US",
            "league_code": None,
            "district_code": None,
            "venue": None,
            "address": None,
            "country": "USA",
            "state": "CA",
            "city": None,
            "timezone": "UTC",
            "start": "2026-04-12",
            "end": "2026-04-13",
            "has_matches": True,
        }
        match = {
            "season": 2025,
            "event": "AEDUS1",
            "id": 1,
            "has_been_played": True,
            "tournament_level": "Quals",
            "series": 0,
            "start_time": "2026-04-12T13:30:00.000Z",
            "teams": TEAMS_2025,
            "scores": {"season": 2025, "red": RED_2025, "blue": RED_2025},
        }
        participations = [
            {
                "season": 2025,
                "event": "AEDUS1",
                "team": t,
                "is_remote": False,
                "stats": {"rank": i + 1},
            }
            for i, t in enumerate((101, 102, 201, 202))
        ]

        with patch.object(ftc, "get_events_ftc", return_value=[event]), patch.object(
            ftc, "get_event_matches_ftc", return_value=[match]
        ), patch.object(ftc, "get_event_teams_ftc", return_value=participations):
            _, objs = ftc.process_year(2025, [], create_objs(2025), cache=False)

        year, team_years, events, team_events, matches, _ = objs
        self.assertEqual(year.year, 2025)
        self.assertIn("2025AEDUS1", events)
        self.assertIn("2025AEDUS1_qm1", matches)
        self.assertEqual(matches["2025AEDUS1_qm1"].event, "2025AEDUS1")
        self.assertEqual(events["2025AEDUS1"].week, 1)
        self.assertEqual(matches["2025AEDUS1_qm1"].week, 1)
        self.assertEqual(len(team_events), 4)
        self.assertEqual(len(team_years), 4)

    def _match(
        self, event: str, time: int, red: int, blue: int, week: int = 1
    ) -> Match:
        return Match(  # type: ignore
            key=f"{event}_qm{time}",
            year=2025,
            event=event,
            week=week,
            elim=False,
            comp_level=CompLevel.QUAL,
            set_number=0,
            match_number=time,
            time=time,
            status=MatchStatus.COMPLETED,
            red_1=101,
            red_2=102,
            blue_1=201,
            blue_2=202,
            red_dq="",
            blue_dq="",
            red_surrogate="",
            blue_surrogate="",
            winner=MatchWinner.RED if red > blue else MatchWinner.BLUE,
            red_score=red,
            blue_score=blue,
            red_no_foul=red,
            blue_no_foul=blue,
            red_foul=0,
            blue_foul=0,
            red_auto=red // 3,
            blue_auto=blue // 3,
            red_teleop=red - red // 3,
            blue_teleop=blue - blue // 3,
        )


if __name__ == "__main__":
    unittest.main()
