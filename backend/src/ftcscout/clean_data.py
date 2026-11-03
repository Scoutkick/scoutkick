from typing import Any, Dict, Optional

from src.ftcscout.breakdown import score_from_raw

# FTCScout returns country as full names with a few known quirks.
COUNTRY_OVERRIDES: Dict[str, str] = {
    "Chinese Taipei": "Taiwan",
}

# FTCScout returns state as an abbreviation already (e.g. TX, CA, ENG, AB).
STATE_OVERRIDES: Dict[str, str] = {}


def clean_country(country: Optional[str]) -> Optional[str]:
    if country is None:
        return None
    return COUNTRY_OVERRIDES.get(country, country)


def clean_state(state: Optional[str]) -> Optional[str]:
    if state is None:
        return None
    return STATE_OVERRIDES.get(state, state)


def clean_match_scores(scores: Dict[str, Any]) -> Dict[str, Any]:
    season = scores.get("season")
    if season is None:
        raise ValueError("FTCScout score is missing season")
    return {
        "red": score_from_raw(season, scores.get("red") or {}),
        "blue": score_from_raw(season, scores.get("blue") or {}),
    }
