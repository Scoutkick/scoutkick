from typing import Any, Dict, List

from src.constants import CURR_YEAR, FIRST_SEASON
from src.models.epa.math import unit_sigmoid

# FTC EPA vector, fixed size so the FRC-era match/team models keep working:
# [total, auto, teleop, endgame, rp_1, rp_2, rp_3, tiebreaker, comp_0..comp_9]
# Slots that a season does not use are named "empty" and stay at zero.
VECTOR_SIZE = 18

BASE_KEYS = [
    "no_foul_points",
    "auto_points",
    "teleop_points",
    "endgame_points",
    "rp_1",
    "rp_2",
    "rp_3",
    "tiebreaker_points",
]

# FTCScout exposes a separate egPoints only in 2022/2023. Later seasons fold
# endgame points into dcPoints.
HAS_ENDGAME = {2022: True, 2023: True, 2024: False, 2025: False, 2026: False}

# Decode (2025-2026) and the 2026-2027 game expose ranking points.
HAS_RP = {2022: False, 2023: False, 2024: False, 2025: True, 2026: True}
HAS_RP3 = {2022: False, 2023: False, 2024: False, 2025: True, 2026: True}
RP_FIELDS = {
    2025: ("movementRp", "goalRp", "patternRp"),
    2026: ("swarmRp", "pollinator1Rp", "pollinator2Rp"),
}
RP_NAMES = {
    2025: ("movement_rp", "goal_rp", "pattern_rp"),
    2026: ("swarm_rp", "pollinator1_rp", "pollinator2_rp"),
}

# Raw FTCScout score field -> stable component name. Order defines comp_i.
COMPONENTS: Dict[int, List[tuple]] = {
    2022: [
        ("autoNavPoints", "auto_nav_points"),
        ("autoConePoints", "auto_cone_points"),
        ("egNavPoints", "eg_nav_points"),
        ("ownershipPoints", "ownership_points"),
        ("circuitPoints", "circuit_points"),
    ],
    2023: [
        ("autoNavPoints", "auto_nav_points"),
        ("autoPixelPoints", "auto_pixel_points"),
        ("purplePoints", "purple_points"),
        ("yellowPoints", "yellow_points"),
        ("dcBackdropPoints", "dc_backdrop_points"),
        ("dcBackstagePoints", "dc_backstage_points"),
        ("mosaicPoints", "mosaic_points"),
        ("setLinePoints", "set_line_points"),
        ("egNavPoints", "eg_nav_points"),
        ("dronePoints", "drone_points"),
    ],
    2024: [
        ("autoParkPoints", "auto_park_points"),
        ("autoSamplePoints", "auto_sample_points"),
        ("autoSpecimenPoints", "auto_specimen_points"),
        ("dcParkPoints", "dc_park_points"),
        ("dcSamplePoints", "dc_sample_points"),
        ("dcSpecimenPoints", "dc_specimen_points"),
    ],
    2025: [
        ("autoLeavePoints", "auto_leave_points"),
        ("autoArtifactPoints", "auto_artifact_points"),
        ("autoPatternPoints", "auto_pattern_points"),
        ("dcBasePoints", "dc_base_points"),
        ("dcArtifactPoints", "dc_artifact_points"),
        ("dcPatternPoints", "dc_pattern_points"),
        ("dcDepotPoints", "dc_depot_points"),
    ],
    2026: [
        ("autoLeavePoints", "auto_leave_points"),
        ("autoParkPoints", "auto_park_points"),
        ("autoHivePoints", "auto_hive_points"),
        ("dcHivePoints", "dc_hive_points"),
        ("dcFlowerPoints", "dc_flower_points"),
        ("dcGardenPoints", "dc_garden_points"),
        ("dcParkPoints", "dc_park_points"),
    ],
}

# FTCScout exposes pixel counts for these 2023 components, not precomputed points.
DERIVED_SCORE_FIELDS = {
    2023: {
        "dcBackdropPoints": lambda raw: (raw.get("dcBackdrop") or 0) * 3,
        "dcBackstagePoints": lambda raw: (raw.get("dcBackstage") or 0),
    }
}

SEASONS = list(range(FIRST_SEASON, CURR_YEAR + 1))
if set(SEASONS) - set(COMPONENTS):
    raise ValueError(
        f"Missing FTC component map for seasons: {sorted(set(SEASONS) - set(COMPONENTS))}"
    )


def _keys(season: int) -> List[str]:
    keys = list(BASE_KEYS)
    if not HAS_ENDGAME.get(season, False):
        keys[3] = "empty"
    if not HAS_RP.get(season, False):
        keys[4] = keys[5] = keys[6] = "empty"
    keys += [name for _, name in COMPONENTS.get(season, [])]
    if len(keys) > VECTOR_SIZE:
        raise ValueError(f"Too many EPA components for season {season}")
    return keys + ["empty"] * (VECTOR_SIZE - len(keys))


key_to_name: Dict[int, Dict[str, str]] = {}
for _season in SEASONS:
    names = {
        "auto": "auto_points",
        "teleop": "teleop_points",
        "tiebreaker": "tiebreaker_points",
    }
    if HAS_ENDGAME.get(_season, False):
        names["endgame"] = "endgame_points"
    if HAS_RP.get(_season, False):
        names.update({f"rp_{i + 1}": name for i, name in enumerate(RP_NAMES[_season])})
    for i, (_, name) in enumerate(COMPONENTS.get(_season, [])):
        names[f"comp_{i}"] = name
    key_to_name[_season] = names

all_keys: Dict[int, List[str]] = {season: _keys(season) for season in SEASONS}

derived_breakdown: Dict[int, Dict[str, List[str]]] = {}


def score_from_raw(season: int, raw: Dict[str, Any]) -> Dict[str, Any]:
    if season not in SEASONS:
        raise ValueError(f"Unsupported FTC season {season}")
    if not raw:
        return {}

    derived = DERIVED_SCORE_FIELDS.get(season, {})
    comps = [
        derived[raw_name](raw) if raw_name in derived else (raw.get(raw_name) or 0)
        for raw_name, _ in COMPONENTS[season]
    ]
    return {
        "total": raw.get("totalPoints"),
        "no_foul": raw.get("totalPointsNp"),
        "foul": raw.get("penaltyPointsByOpp"),
        "auto": raw.get("autoPoints"),
        "teleop": raw.get("dcPoints"),
        "endgame": raw.get("egPoints") if HAS_ENDGAME.get(season) else None,
        "rp_1": raw.get(RP_FIELDS[season][0]) if HAS_RP.get(season) else None,
        "rp_2": raw.get(RP_FIELDS[season][1]) if HAS_RP.get(season) else None,
        "rp_3": raw.get(RP_FIELDS[season][2]) if HAS_RP3.get(season) else None,
        "comps": comps,
    }


def post_process_breakdown(
    season: int, key: str, breakdown: Any, opp_breakdown: Any
) -> Any:
    if HAS_RP.get(season, False):
        breakdown[4] = unit_sigmoid(breakdown[4])
        breakdown[5] = unit_sigmoid(breakdown[5])
        if HAS_RP3.get(season, False):
            breakdown[6] = unit_sigmoid(breakdown[6])
    return breakdown


def get_score_from_breakdown(
    season: int,
    key: str,
    breakdown: Any,
    opp_breakdown: Any,
    rp_1_pred: float,
    rp_2_pred: float,
    rp_3_pred: float,
    elim: bool,
) -> float:
    # FTCScout reports no-foul points directly; penalties are added by the caller.
    return breakdown[0]


def post_process_attrib(season: int, epa: Any, err: Any, elim: bool) -> Any:
    attrib = epa + err
    if HAS_RP.get(season, False) and elim:
        attrib[4] = epa[4]
        attrib[5] = epa[5]
        if HAS_RP3.get(season, False):
            attrib[6] = epa[6]
    return attrib
