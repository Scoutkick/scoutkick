import statistics
from typing import Callable, Dict, List, Optional, Tuple

from src.db.models import Match, Year
from src.types.enums import MatchStatus
from src.utils.utils import r

MIN_CALIBRATION_SCORES = 100


def get_calibration_matches(matches: List[Match]) -> List[Match]:
    by_week: Dict[int, List[Match]] = {}
    for match in matches:
        if match.status == MatchStatus.COMPLETED and 1 <= match.week < 8:
            by_week.setdefault(match.week, []).append(match)

    first_week = by_week.get(1, [])
    calibration: List[Match] = []
    for week in sorted(by_week):
        calibration.extend(by_week[week])
        if 2 * len(calibration) >= MIN_CALIBRATION_SCORES:
            return calibration

    # ponytail: <50 matches falls back to week 1; revisit after evaluation.
    return first_week


def process_year(year: Year, matches: List[Match]) -> Year:
    calibration = get_calibration_matches(matches)

    def get_mean(
        red_accessor: Callable[[Match], Optional[float]],
        blue_accessor: Callable[[Match], Optional[float]],
    ) -> float:
        arr: List[Optional[float]] = [red_accessor(x) for x in calibration] + [
            blue_accessor(x) for x in calibration
        ]
        clean_arr: List[float] = [x for x in arr if x is not None]
        if len(clean_arr) < 1:
            return 0
        return r(statistics.mean(clean_arr), 2)

    def get_mean_sd(
        red_accessor: Callable[[Match], Optional[float]],
        blue_accessor: Callable[[Match], Optional[float]],
    ) -> Tuple[float, float]:
        arr: List[Optional[float]] = [red_accessor(x) for x in calibration] + [
            blue_accessor(x) for x in calibration
        ]
        clean_arr: List[float] = [x for x in arr if x is not None]
        if len(clean_arr) < 2:
            return 0, 0

        mean = statistics.mean(clean_arr)
        sd = statistics.stdev(clean_arr)
        return r(mean, 2), r(sd, 2)

    year.score_mean, year.score_sd = get_mean_sd(
        lambda m: m.red_score, lambda m: m.blue_score
    )
    year.no_foul_mean, _ = get_mean_sd(
        lambda m: m.red_no_foul, lambda m: m.blue_no_foul
    )
    year.foul_mean = get_mean(lambda m: m.red_foul, lambda m: m.blue_foul)
    year.auto_mean = get_mean(lambda m: m.red_auto, lambda m: m.blue_auto)
    year.teleop_mean = get_mean(lambda m: m.red_teleop, lambda m: m.blue_teleop)
    year.endgame_mean = get_mean(lambda m: m.red_endgame, lambda m: m.blue_endgame)
    year.rp_1_mean = get_mean(lambda m: m.red_rp_1, lambda m: m.blue_rp_1)
    year.rp_2_mean = get_mean(lambda m: m.red_rp_2, lambda m: m.blue_rp_2)
    year.rp_3_mean = get_mean(lambda m: m.red_rp_3, lambda m: m.blue_rp_3)
    year.tiebreaker_mean = get_mean(
        lambda m: m.red_tiebreaker, lambda m: m.blue_tiebreaker
    )

    for i in range(0, 10):
        mean = get_mean(
            lambda m: getattr(m, f"red_comp_{i}"),
            lambda m: getattr(m, f"blue_comp_{i}"),
        )
        setattr(year, f"comp_{i}_mean", mean)

    return year
