from typing import Any, Dict, List, Optional

from src.ftcscout.constants import COMPETITION_EVENT_TYPES, EVENT_BLACKLIST
from src.ftcscout.main import get_ftcscout
from src.ftcscout.types import FtcEvent, FtcMatch, FtcScores, FtcTeam, FtcTeamEvent, FtcTeamMatch
from src.types.enums import EventType


def _event_type(raw_type: Optional[str]) -> Optional[EventType]:
    if raw_type is None:
        return None
    try:
        return EventType(raw_type)
    except ValueError:
        return None


def get_teams(cache: bool = True) -> List[FtcTeam]:
    out: List[FtcTeam] = []
    data = get_ftcscout("/teams/search", cache=cache)
    if type(data) is bool:
        return out
    for t in data:
        if t.get("number") is None:
            continue
        out.append(
            {
                "number": t.get("number"),
                "name": t.get("name"),
                "school_name": t.get("schoolName"),
                "city": t.get("city"),
                "state": t.get("state"),
                "country": t.get("country"),
                "rookie_year": t.get("rookieYear"),
            }
        )
    return out


def get_events(season: int, cache: bool = True) -> List[FtcEvent]:
    out: List[FtcEvent] = []
    data = get_ftcscout(f"/events/search/{season}", cache=cache)
    if type(data) is bool:
        return out

    for e in data:
        code = e.get("code")
        if not code or f"{season}{code}" in EVENT_BLACKLIST:
            continue

        etype = _event_type(e.get("type"))
        if etype not in COMPETITION_EVENT_TYPES:
            continue

        if e.get("remote"):
            continue

        out.append(
            {
                "season": season,
                "code": code,
                "division_code": e.get("divisionCode"),
                "name": e.get("name") or code,
                "remote": e.get("remote") or False,
                "hybrid": e.get("hybrid") or False,
                "published": e.get("published") or False,
                "type": etype.value,
                "region_code": e.get("regionCode"),
                "league_code": e.get("leagueCode"),
                "district_code": e.get("districtCode"),
                "venue": e.get("venue"),
                "address": e.get("address"),
                "country": e.get("country"),
                "state": e.get("state"),
                "city": e.get("city"),
                "timezone": e.get("timezone") or "UTC",
                "start": e.get("start") or "",
                "end": e.get("end") or "",
                "has_matches": e.get("hasMatches") or False,
            }
        )

    return out


def _team_matches(raw_teams: List[Dict[str, Any]]) -> List[FtcTeamMatch]:
    out: List[FtcTeamMatch] = []
    for t in raw_teams:
        if t.get("teamNumber") is None:
            continue
        out.append(
            {
                "team": t.get("teamNumber"),
                "alliance": t.get("alliance") or "",
                "station": t.get("station") or "",
                "alliance_role": t.get("allianceRole") or "",
                "surrogate": t.get("surrogate") or False,
                "no_show": t.get("noShow") or False,
                "dq": t.get("dq") or False,
                "on_field": t.get("onField") if t.get("onField") is not None else True,
            }
        )
    return out


def get_event_matches(season: int, code: str, cache: bool = True) -> List[FtcMatch]:
    out: List[FtcMatch] = []
    data = get_ftcscout(f"/events/{season}/{code}/matches", cache=cache)
    if type(data) is bool:
        return out

    for m in data:
        scores: Optional[FtcScores] = m.get("scores")
        out.append(
            {
                "season": season,
                "event": code,
                "id": m.get("id"),
                "has_been_played": m.get("hasBeenPlayed") or False,
                "tournament_level": m.get("tournamentLevel") or "Quals",
                "series": m.get("series") or 0,
                "start_time": m.get("scheduledStartTime"),
                "teams": _team_matches(m.get("teams") or []),
                "scores": scores,
            }
        )

    return out


def get_event_teams(season: int, code: str, cache: bool = True) -> List[FtcTeamEvent]:
    out: List[FtcTeamEvent] = []
    data = get_ftcscout(f"/events/{season}/{code}/teams", cache=cache)
    if type(data) is bool:
        return out
    for t in data:
        team = t.get("teamNumber")
        if team is None:
            continue
        out.append(
            {
                "season": season,
                "event": code,
                "team": team,
                "is_remote": t.get("isRemote") or False,
                "stats": t.get("stats"),
            }
        )
    return out
