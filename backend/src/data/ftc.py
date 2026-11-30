from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple

from src.constants import CURR_YEAR
from src.data.utils import objs_type
from src.db.functions import remove_teams_with_no_events
from src.db.models import Event, Match, Team, TeamEvent, TeamYear
from src.ftcscout.clean_data import clean_country, clean_match_scores, clean_state
from src.ftcscout.constants import TOURNAMENT_LEVEL_MAPPING
from src.ftcscout.read_ftcscout import get_event_matches as get_event_matches_ftc
from src.ftcscout.read_ftcscout import get_event_teams as get_event_teams_ftc
from src.ftcscout.read_ftcscout import get_events as get_events_ftc
from src.ftcscout.read_ftcscout import get_teams as get_teams_ftc
from src.ftcscout.types import FtcEvent, FtcMatch, FtcTeamMatch
from src.types.enums import CompLevel, EventStatus, EventType, MatchStatus, MatchWinner
from src.utils.utils import get_team_event_key, get_team_year_key


def get_timestamp_from_str(date: str) -> int:
    if not date:
        return 0
    return int(
        datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    )


def get_timestamp_from_iso(s: Optional[str]) -> Optional[int]:
    if not s:
        return None
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    except (ValueError, TypeError):
        return None


def _event_week(
    start_date: Optional[date], first_week_monday: Optional[date], is_champs: bool
) -> int:
    if is_champs:
        return 8
    if start_date is None or first_week_monday is None:
        return 0
    return min(7, (start_date - first_week_monday).days // 7 + 1)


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
    cleaned = clean_match_scores(scores)
    red = cleaned.get("red")
    blue = cleaned.get("blue")
    if not red or not blue:
        return None
    r = red.get("total")
    b = blue.get("total")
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


def _has_missing_team(teams: List[FtcTeamMatch], alliance: str) -> bool:
    # ponytail: no-show/onField=False means the score was a 1v2; uniform /2
    # attribution would corrupt both teams, so the caller skips the match.
    return any(
        t["alliance"] == alliance and (t["no_show"] or not t["on_field"]) for t in teams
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
    if _has_missing_team(m["teams"], "Red") or _has_missing_team(m["teams"], "Blue"):
        return None

    status = MatchStatus.COMPLETED if m["has_been_played"] else MatchStatus.UPCOMING
    scores = m["scores"]
    winner = get_winner(scores) if status == MatchStatus.COMPLETED else None

    cleaned = clean_match_scores(scores) if scores else {}
    red_s = cleaned.get("red") or {}
    blue_s = cleaned.get("blue") or {}

    if status == MatchStatus.COMPLETED and (
        red_s.get("total") is None or blue_s.get("total") is None
    ):
        # A completed match without both scores would otherwise update EPA with zeros.
        return None

    match_time = get_timestamp_from_iso(m["start_time"]) or get_match_time(
        level, series, match_number, event_time
    )

    match_obj = Match(
        key=key,
        year=season,
        event=f"{season}{code}",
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
        red_score=red_s.get("total"),
        blue_score=blue_s.get("total"),
        red_no_foul=red_s.get("no_foul"),
        blue_no_foul=blue_s.get("no_foul"),
        red_foul=red_s.get("foul"),
        blue_foul=blue_s.get("foul"),
        red_auto=red_s.get("auto"),
        blue_auto=blue_s.get("auto"),
        red_teleop=red_s.get("teleop"),
        blue_teleop=blue_s.get("teleop"),
        red_endgame=red_s.get("endgame"),
        blue_endgame=blue_s.get("endgame"),
        red_rp_1=red_s.get("rp_1"),
        blue_rp_1=blue_s.get("rp_1"),
        red_rp_2=red_s.get("rp_2"),
        blue_rp_2=blue_s.get("rp_2"),
        red_rp_3=red_s.get("rp_3"),
        blue_rp_3=blue_s.get("rp_3"),
    )

    for i in range(10):
        setattr(match_obj, f"red_comp_{i}", _comp(red_s, i))
        setattr(match_obj, f"blue_comp_{i}", _comp(blue_s, i))

    return match_obj


def _comp(scores: Dict[str, object], index: int) -> Optional[float]:
    comps = scores.get("comps") or []
    return comps[index] if index < len(comps) else None  # type: ignore


def load_teams(cache: bool = True) -> List[Team]:
    return [
        Team(
            team=t["number"],
            name=(t["name"] or str(t["number"]))[:100],
            country=clean_country(t["country"]),
            state=clean_state(t["state"]),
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
    cache: bool = True,
) -> Tuple[List[Team], objs_type]:
    # ponytail: FTCScout REST has no etags, so always refetch. Add date-based
    # refresh later if throughput matters.
    year_obj, ty_dict, ev_dict, te_dict, m_dict, etags_dict = objs

    teams_dict: Dict[int, Team] = {t.team: t for t in teams}
    all_teams: Set[int] = set()

    # only events with played matches matter for EPA
    events = [ev for ev in get_events_ftc(year_num, cache=cache) if ev["has_matches"]]
    event_dates = {
        ev["code"]: datetime.strptime(ev["start"], "%Y-%m-%d").date()
        for ev in events
        if ev["start"]
    }
    regular_dates = [
        event_dates[ev["code"]]
        for ev in events
        if ev["code"] in event_dates and not EventType(ev["type"]).is_champs()
    ]
    first_date = min(regular_dates, default=None)
    first_week_monday = (
        first_date - timedelta(days=first_date.weekday()) if first_date else None
    )

    def load_event(ev: FtcEvent) -> Tuple[FtcEvent, list, list]:
        code = ev["code"]
        matches = get_event_matches_ftc(year_num, code, cache=cache)
        participations = get_event_teams_ftc(year_num, code, cache=cache)
        return ev, matches, participations

    # requests is blocking; parallelize per-event fetches across threads
    loaded: List[Tuple[FtcEvent, list, list]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(load_event, ev) for ev in events]
        for future in as_completed(futures):
            try:
                loaded.append(future.result())
            except Exception as e:
                print(f"FTCScout event load failed: {e}")

    for ev, matches, participations in loaded:
        code = ev["code"]
        key = f"{year_num}{code}"
        etype = EventType(ev["type"])
        event_time = get_timestamp_from_str(ev["start"])
        week = _event_week(event_dates.get(code), first_week_monday, etype.is_champs())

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
            country=clean_country(ev["country"]),
            state=clean_state(ev["state"]),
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

        all_teams.update(event_teams)

        for team in event_teams:
            if team not in teams_dict:
                teams_dict[team] = Team(
                    team=team,
                    name=str(team),
                    country=None,
                    state=None,
                    rookie_year=None,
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
