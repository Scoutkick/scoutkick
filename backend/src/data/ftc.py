import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

from src.constants import CURR_YEAR
from src.data.utils import objs_type
from src.db.functions import remove_teams_with_no_events
from src.db.models import Event, Match, Team, TeamEvent, TeamYear
from src.ftcscout.constants import TOURNAMENT_LEVEL_MAPPING
from src.ftcscout.read_ftcscout import (
    get_event_matches as get_event_matches_ftc,
    get_event_teams as get_event_teams_ftc,
    get_events as get_events_ftc,
    get_teams as get_teams_ftc,
)
from src.ftcscout.types import FtcMatch, FtcTeamMatch
from src.types.enums import CompLevel, EventStatus, EventType, MatchStatus, MatchWinner
from src.utils.utils import get_team_event_key, get_team_year_key


def get_timestamp_from_str(date: str) -> int:
    return int(time.mktime(datetime.strptime(date, "%Y-%m-%d").timetuple()))


def get_timestamp_from_iso(s: Optional[str]) -> Optional[int]:
    if not s:
        return None
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except (ValueError, TypeError):
        return None


def get_match_number(match_id: int) -> int:
    return match_id % 1000


def get_match_key(
    season: int, code: str, level: CompLevel, series: int, match_number: int
) -> str:
    prefix = f"{season}{code}"
    if level == CompLevel.QUAL:
        return f"{prefix}_qm{match_number}"
    elif level == CompLevel.SEMI:
        return f"{prefix}_sf{series}m{match_number}"
    elif level == CompLevel.FINAL:
        return f"{prefix}_f{series}m{match_number}"
    return f"{prefix}_de{series}m{match_number}"


def get_match_time(
    level: CompLevel, series: int, match_number: int, event_time: int
) -> int:
    if level == CompLevel.QUAL:
        return event_time + match_number
    if level == CompLevel.SEMI:
        return event_time + 400 + 10 * series + match_number
    if level == CompLevel.FINAL:
        return event_time + 500 + match_number
    return event_time + 600 + 10 * series + match_number  # DOUBLE_ELIM


def get_winner(scores: Optional[dict]) -> Optional[MatchWinner]:
    if not scores:
        return None
    red = scores.get("red")
    blue = scores.get("blue")
    if not red or not blue:
        return None
    r = red.get("totalPoints")
    b = blue.get("totalPoints")
    if r is None or b is None:
        return None
    if r > b:
        return MatchWinner.RED
    if b > r:
        return MatchWinner.BLUE
    return MatchWinner.TIE


def _on_field_teams(teams: List[FtcTeamMatch], alliance: str) -> List[int]:
    by_station = {t["station"]: t for t in teams if t["alliance"] == alliance}
    out: List[int] = []
    for station in ("One", "Two"):
        t = by_station.get(station)
        if t is not None and t["team"] is not None:
            out.append(t["team"])
    return out


def _dq_str(teams: List[FtcTeamMatch], alliance: str) -> str:
    return ",".join(
        str(t["team"]) for t in teams if t["alliance"] == alliance and t["dq"]
    )


def _surrogate_str(teams: List[FtcTeamMatch], alliance: str) -> str:
    return ",".join(
        str(t["team"]) for t in teams if t["alliance"] == alliance and t["surrogate"]
    )


def match_to_obj(
    m: FtcMatch, season: int, code: str, week: int, event_time: int
) -> Optional[Match]:
    level = TOURNAMENT_LEVEL_MAPPING.get(m["tournament_level"], CompLevel.QUAL)
    series = m["series"]
    match_number = get_match_number(m["id"])
    key = get_match_key(season, code, level, series, match_number)

    red = _on_field_teams(m["teams"], "Red")
    blue = _on_field_teams(m["teams"], "Blue")
    if len(red) < 2 or len(blue) < 2:
        return None

    status = MatchStatus.COMPLETED if m["has_been_played"] else MatchStatus.UPCOMING
    scores = m["scores"]
    winner = get_winner(scores) if status == MatchStatus.COMPLETED else None

    red_s = (scores or {}).get("red") or {}
    blue_s = (scores or {}).get("blue") or {}

    match_time = get_timestamp_from_iso(m["start_time"]) or get_match_time(
        level, series, match_number, event_time
    )

    return Match(
        key=key,
        year=season,
        event=code,
        week=week,
        elim=level != CompLevel.QUAL,
        comp_level=level,
        set_number=series,
        match_number=match_number,
        time=match_time,
        predicted_time=None,
        status=status,
        video=None,
        red_1=red[0],
        red_2=red[1],
        red_3=None,
        red_dq=_dq_str(m["teams"], "Red"),
        red_surrogate=_surrogate_str(m["teams"], "Red"),
        blue_1=blue[0],
        blue_2=blue[1],
        blue_3=None,
        blue_dq=_dq_str(m["teams"], "Blue"),
        blue_surrogate=_surrogate_str(m["teams"], "Blue"),
        winner=winner,
        red_score=red_s.get("totalPoints"),
        blue_score=blue_s.get("totalPoints"),
        red_no_foul=red_s.get("totalPointsNp"),
        blue_no_foul=blue_s.get("totalPointsNp"),
        red_foul=red_s.get("penaltyPointsByOpp"),
        blue_foul=blue_s.get("penaltyPointsByOpp"),
        red_auto=red_s.get("autoPoints"),
        blue_auto=blue_s.get("autoPoints"),
        red_teleop=red_s.get("dcPoints"),
        blue_teleop=blue_s.get("dcPoints"),
        red_endgame=red_s.get("egPoints"),
        blue_endgame=blue_s.get("egPoints"),
        red_rp_1=red_s.get("movementRp"),
        blue_rp_1=blue_s.get("movementRp"),
        red_rp_2=red_s.get("goalRp"),
        blue_rp_2=blue_s.get("goalRp"),
        red_rp_3=red_s.get("patternRp"),
        blue_rp_3=blue_s.get("patternRp"),
    )


def load_teams(cache: bool = True) -> List[Team]:
    return [
        Team(
            team=t["number"],
            name=(t["name"] or str(t["number"]))[:100],
            country=t["country"],
            state=t["state"],
            rookie_year=t["rookie_year"],
        )
        for t in get_teams_ftc(cache=cache)
    ]


def get_event_status(matches: List[FtcMatch], year_num: int) -> EventStatus:
    if len(matches) == 0:
        return EventStatus.UPCOMING if year_num == CURR_YEAR else EventStatus.INVALID
    num_upcoming = len([m for m in matches if not m["has_been_played"]])
    return EventStatus.ONGOING if num_upcoming > 0 else EventStatus.COMPLETED


def process_year(
    year_num: int,
    teams: List[Team],
    objs: objs_type,
    partial: bool = False,
    cache: bool = True,
) -> Tuple[List[Team], objs_type]:
    # ponytail: FTCScout REST has no etags, so partial refresh isn't supported yet;
    # always refetch. Add date-based refresh later if throughput matters.
    year_obj, ty_dict, ev_dict, te_dict, m_dict, etags_dict = objs

    teams_dict: Dict[int, Team] = {t.team: t for t in teams}
    all_teams: Set[int] = set()

    # only events with played matches matter for EPA
    events = [ev for ev in get_events_ftc(year_num, cache=cache) if ev["has_matches"]]

    def load_event(ev: dict) -> Tuple[dict, list, list]:
        code = ev["code"]
        matches = get_event_matches_ftc(year_num, code, cache=cache)
        participations = get_event_teams_ftc(year_num, code, cache=cache)
        return ev, matches, participations

    # requests is blocking; parallelize per-event fetches across threads
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(load_event, ev) for ev in events]
        loaded = [f.result() for f in as_completed(futures)]

    for ev, matches, participations in loaded:
        code = ev["code"]
        key = f"{year_num}{code}"
        etype = EventType(ev["type"])
        event_time = get_timestamp_from_str(ev["start"])
        week = 8 if etype.is_champs() else 0

        event_teams: Set[int] = set()
        rankings: Dict[int, int] = {}
        for p in participations:
            event_teams.add(p["team"])
            stats = p["stats"]
            if stats and stats.get("rank") is not None:
                rankings[p["team"]] = stats["rank"]

        status = get_event_status(matches, year_num)
        if status == EventStatus.INVALID:
            continue

        event_obj = Event(
            key=key,
            year=year_num,
            name=ev["name"][:100],
            time=event_time,
            country=ev["country"],
            state=ev["state"],
            district=ev["district_code"],
            start_date=ev["start"],
            end_date=ev["end"],
            type=etype,
            week=week,
            video=None,
            status=status,
        )
        ev_dict[key] = event_obj

        for m in matches:
            match_obj = match_to_obj(m, year_num, code, week, event_time)
            if match_obj is None:
                continue
            m_dict[match_obj.key] = match_obj
            for team in match_obj.get_red() + match_obj.get_blue():
                event_teams.add(team)
                all_teams.add(team)

        for team in event_teams:
            if team not in teams_dict:
                teams_dict[team] = Team(
                    team=team, name=str(team), country=None, state=None, rookie_year=None
                )
            team_obj = teams_dict[team]

            te_key = get_team_event_key(team, key)
            curr_te = te_dict.get(te_key)
            if curr_te is None:
                curr_te = TeamEvent(
                    id=None,
                    team=team,
                    year=year_num,
                    event=key,
                    time=event_time,
                    team_name=team_obj.name[:100],
                    event_name=event_obj.name[:100],
                    country=event_obj.country,
                    state=event_obj.state,
                    district=event_obj.district,
                    type=event_obj.type,
                    week=week,
                    status=status,
                    first_event=False,
                    rank=None,
                    num_teams=None,
                    elim_alliance=None,
                    is_captain=None,
                )
            curr_te.rank = rankings.get(team, curr_te.rank)
            curr_te.num_teams = len(event_teams)
            te_dict[te_key] = curr_te

    for team in all_teams:
        team_obj = teams_dict[team]
        ty_key = get_team_year_key(team, year_num)
        curr_ty = ty_dict.get(ty_key)
        if curr_ty is None:
            curr_ty = TeamYear(
                id=None,
                year=year_num,
                team=team,
                name=team_obj.name,
                country=team_obj.country,
                state=team_obj.state,
                district=None,
                rookie_year=team_obj.rookie_year,
                next_event_key=None,
                next_event_name=None,
                next_event_week=None,
                next_event_start_date=None,
            )
        ty_dict[ty_key] = curr_ty

    orig_teams = {t.team for t in teams}
    new_teams = [t for t in teams_dict.values() if t.team not in orig_teams]

    return new_teams, (
        year_obj,
        ty_dict,
        ev_dict,
        te_dict,
        m_dict,
        etags_dict,
    )


def post_process() -> None:
    remove_teams_with_no_events()
