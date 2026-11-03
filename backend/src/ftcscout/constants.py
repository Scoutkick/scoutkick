from typing import Dict, List

from src.types.enums import CompLevel, EventType

# FTCScout REST API (no auth required)
READ_PREFIX = "https://api.ftcscout.org/rest/v1"


def season_label(season: int) -> str:
    """FTC seasons span two calendar years: 2025 -> '2025-2026'."""
    return f"{season}-{season + 1}"


# tournamentLevel (REST string) -> backend CompLevel
TOURNAMENT_LEVEL_MAPPING: Dict[str, CompLevel] = {
    "Quals": CompLevel.QUAL,
    "Semis": CompLevel.SEMI,
    "Finals": CompLevel.FINAL,
    "DoubleElim": CompLevel.DOUBLE_ELIM,
}

# Event types treated as official competition (exclude non-competition types)
COMPETITION_EVENT_TYPES: List[EventType] = [
    EventType.SCRIMMAGE,
    EventType.LEAGUE_MEET,
    EventType.QUALIFIER,
    EventType.LEAGUE_TOURNAMENT,
    EventType.CHAMPIONSHIP,
    EventType.FIRST_CHAMPIONSHIP,
    EventType.SUPER_QUALIFIER,
    EventType.OFFSEASON,
    EventType.PREMIER,
]

# FTC team numbers are 5+ digits; no FRC-style placeholder range needed
PLACEHOLDER_TEAMS: List[int] = []

EVENT_BLACKLIST: List[str] = []
MATCH_BLACKLIST: List[str] = []
