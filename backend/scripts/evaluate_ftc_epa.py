"""Compare stored EPA predictions with simple baselines for one FTC season.

Usage (from backend/):
    python scripts/evaluate_ftc_epa.py --season 2025
    python scripts/evaluate_ftc_epa.py --season 2025 --no-opr
"""

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.db.read import get_matches, get_year  # noqa: E402
from src.ftcscout.constants import season_label  # noqa: E402
from src.ftcscout.read_ftcscout import get_event_teams  # noqa: E402
from src.types.enums import MatchStatus, MatchWinner  # noqa: E402


def _prob(red: float, blue: float, sd: float) -> float:
    score_diff = max(-60.0, min(60.0, (red - blue) / max(sd, 1.0)))
    return 1.0 / (1.0 + math.exp(-score_diff))


def _score_metrics(rows) -> dict:
    if not rows:
        return {"n": 0}
    pairs = [
        (r[actual], r[predicted])
        for r in rows
        for actual, predicted in (
            ("actual_red", "pred_red"),
            ("actual_blue", "pred_blue"),
        )
    ]
    errors = [abs(actual - predicted) for actual, predicted in pairs]
    sq = [(actual - predicted) ** 2 for actual, predicted in pairs]
    return {
        "n": len(rows),
        "mae": sum(errors) / len(errors),
        "rmse": math.sqrt(sum(sq) / len(sq)),
    }


def _win_metrics(rows) -> dict:
    rows = [r for r in rows if r["actual_win"] is not None]
    if not rows:
        return {"n": 0}
    correct = sum((r["prob"] >= 0.5) == (r["actual_win"] == 1) for r in rows)
    brier = sum((r["prob"] - r["actual_win"]) ** 2 for r in rows) / len(rows)
    return {"n": len(rows), "acc": correct / len(rows), "brier": brier}


def _opr_by_team(team_events) -> dict:
    return {
        row["team"]: float(value)
        for row in team_events
        if (value := ((row.get("stats") or {}).get("opr") or {}).get("totalPoints"))
        is not None
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--no-opr", action="store_true")
    parser.add_argument("--opr-event-limit", type=int, default=20)
    args = parser.parse_args()

    year = get_year(args.season)
    if year is None:
        raise SystemExit(f"No stored data for season {args.season}")
    sd = year.score_sd or 1.0

    matches = [
        m
        for m in get_matches(year=args.season)
        if m.status == MatchStatus.COMPLETED
        and m.red_score is not None
        and m.blue_score is not None
    ]
    matches.sort(key=lambda m: m.time)
    calibration_event = matches[0].event if matches else None

    opr: dict = {}
    opr_events = sorted(
        {m.event for m in matches if m.event != calibration_event},
        key=lambda event: min(m.time for m in matches if m.event == event),
    )
    if args.opr_event_limit > 0:
        opr_events = opr_events[: args.opr_event_limit]
    if not args.no_opr:
        for event in opr_events:
            try:
                event_code = (
                    event[len(str(args.season)) :]
                    if event.startswith(str(args.season))
                    else event
                )
                event_opr = _opr_by_team(
                    get_event_teams(args.season, event_code, cache=False)
                )
                if event_opr:
                    opr[event] = event_opr
            except Exception as e:  # ponytail: OPR is optional metadata
                print(f"opr unavailable for {event}: {e}")

    team_sum: dict = {}
    team_count: dict = {}
    default = (year.score_mean or year.no_foul_mean or 0) / 2

    epa_rows, mean_rows, opr_rows = [], [], []
    for m in matches:
        include_in_metrics = m.event != calibration_event
        red_teams = m.get_red()
        blue_teams = m.get_blue()
        actual_win = None
        winner = m.get_winner()
        if winner == MatchWinner.RED:
            actual_win = 1
        elif winner == MatchWinner.BLUE:
            actual_win = 0

        base = {"actual_win": actual_win}
        if (
            include_in_metrics
            and m.epa_red_score_pred is not None
            and m.epa_blue_score_pred is not None
        ):
            epa_rows.append(
                {
                    **base,
                    "actual_red": m.red_score,
                    "actual_blue": m.blue_score,
                    "pred_red": m.epa_red_score_pred,
                    "pred_blue": m.epa_blue_score_pred,
                    "prob": (m.epa_win_prob if m.epa_win_prob is not None else 0.5),
                }
            )

        red_mean = sum(
            team_sum.get(t, default) / max(team_count.get(t, 1), 1) for t in red_teams
        )
        blue_mean = sum(
            team_sum.get(t, default) / max(team_count.get(t, 1), 1) for t in blue_teams
        )
        if include_in_metrics:
            mean_rows.append(
                {
                    **base,
                    "actual_red": m.red_score,
                    "actual_blue": m.blue_score,
                    "pred_red": red_mean,
                    "pred_blue": blue_mean,
                    "prob": _prob(red_mean, blue_mean, sd),
                }
            )

        if include_in_metrics and m.event in opr:
            red_opr = sum(opr[m.event].get(t, 0) for t in red_teams)
            blue_opr = sum(opr[m.event].get(t, 0) for t in blue_teams)
            opr_rows.append(
                {
                    **base,
                    "actual_red": m.red_score,
                    "actual_blue": m.blue_score,
                    "pred_red": red_opr,
                    "pred_blue": blue_opr,
                    "prob": _prob(red_opr, blue_opr, sd),
                }
            )

        for team, score in [(t, m.red_score) for t in red_teams] + [
            (t, m.blue_score) for t in blue_teams
        ]:
            team_sum[team] = team_sum.get(team, 0.0) + score
            team_count[team] = team_count.get(team, 0) + 1

    print(
        f"FTC season {season_label(args.season)} "
        f"({len(matches)} completed matches; excluding calibration event {calibration_event})"
    )
    opr_label = "OPR_final_sample" if args.opr_event_limit > 0 else "OPR_final"
    if not opr_rows and not args.no_opr:
        print("  OPR_final unavailable: FTCScout returned no event OPR data")
    for name, rows in [
        ("EPA", epa_rows),
        ("team_mean", mean_rows),
        (opr_label, opr_rows),
    ]:
        if not rows:
            continue
        sm = _score_metrics(rows)
        wm = _win_metrics(rows)
        print(
            f"  {name:10s} n={sm['n']:5d} "
            f"score_mae={sm['mae']:6.2f} "
            f"score_rmse={sm['rmse']:6.2f} "
            f"acc={wm.get('acc', 0):.3f} brier={wm.get('brier', 0):.4f}"
        )


if __name__ == "__main__":
    main()
