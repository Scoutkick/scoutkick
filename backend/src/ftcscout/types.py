from typing import Any, Dict, List, Optional, TypedDict


class FtcTeam(TypedDict):
    number: int
    name: Optional[str]
    school_name: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    rookie_year: Optional[int]


class FtcEvent(TypedDict):
    season: int
    code: str
    division_code: Optional[str]
    name: str
    remote: bool
    hybrid: bool
    published: bool
    type: str
    region_code: Optional[str]
    league_code: Optional[str]
    district_code: Optional[str]
    venue: Optional[str]
    address: Optional[str]
    country: Optional[str]
    state: Optional[str]
    city: Optional[str]
    timezone: str
    start: str
    end: str
    has_matches: bool


class FtcTeamMatch(TypedDict):
    team: int
    alliance: str  # "Red" | "Blue" | "Solo"
    station: str  # "One" | "Two" | "NotOnField" | "Solo"
    alliance_role: str  # "Captain" | "FirstPick" | "SecondPick" | "Solo"
    surrogate: bool
    no_show: bool
    dq: bool
    on_field: bool


# Trad scores: {"season", "eventCode", "matchId", "red": {...}, "blue": {...}}
# Remote scores: {"season", "eventCode", "matchId", "alliance": "Solo", ...}
# Breakdown fields are dynamic per season (autoPoints, dcPoints, egPoints,
# totalPointsNp, totalPoints, ...), so kept as a raw dict.
FtcScores = Dict[str, Any]


class FtcMatch(TypedDict):
    season: int
    event: str
    id: int
    has_been_played: bool
    tournament_level: str  # "Quals" | "Semis" | "Finals" | "DoubleElim"
    series: int
    start_time: Optional[str]
    teams: List[FtcTeamMatch]
    scores: Optional[FtcScores]


class FtcTeamEvent(TypedDict):
    season: int
    event: str
    team: int
    is_remote: bool
    stats: Optional[Dict[str, Any]]  # rank, rp, tot, avg, opr, ... (dynamic)
