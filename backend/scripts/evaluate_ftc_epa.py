"""Evaluate stored FTC EPA winner probabilities by season.

Usage (from backend/):
    python scripts/evaluate_ftc_epa.py --season 2025
"""

import argparse
import math
import os
import statistics
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.avg import get_calibration_matches  # noqa: E402
from src.db.read import get_matches, get_year  # noqa: E402
from src.ftcscout.constants import season_label  # noqa: E402
from src.types.enums import MatchStatus, MatchWinner  # noqa: E402

EPS = 1e-15


def _metrics(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {
            "n": 0,
            "decisive_n": 0,
            "ties": 0,
            "accuracy": None,
            "brier": float("nan"),
            "log_loss": float("nan"),
            "calibration_bias": float("nan"),
        }

    decisive = [row for row in rows if row["actual"] != 0.5]
    brier = sum((row["prob"] - row["actual"]) ** 2 for row in rows) / len(rows)
    log_loss = -sum(
        row["actual"] * math.log(max(EPS, row["prob"]))
        + (1 - row["actual"]) * math.log(max(EPS, 1 - row["prob"]))
        for row in rows
    ) / len(rows)

    result: Dict[str, Any] = {
        "n": len(rows),
        "decisive_n": len(decisive),
        "ties": len(rows) - len(decisive),
        "brier": brier,
        "log_loss": log_loss,
        "calibration_bias": statistics.mean(row["prob"] for row in rows)
        - statistics.mean(row["actual"] for row in rows),
    }
    if decisive:
        result["accuracy"] = sum(
            (row["prob"] >= 0.5) == (row["actual"] == 1) for row in decisive
        ) / len(decisive)
    else:
        result["accuracy"] = None
    return result


def _actual_outcome(winner: Optional[MatchWinner]) -> Optional[float]:
    if winner == MatchWinner.RED:
        return 1.0
    if winner == MatchWinner.BLUE:
        return 0.0
    if winner == MatchWinner.TIE:
        return 0.5
    return None


def _evaluation_rows(matches) -> tuple:
    matches = sorted(matches, key=lambda m: (m.time, m.event, m.key))
    calibration = get_calibration_matches(matches)
    calibration_keys = {match.key for match in calibration}
    calibration_event = calibration[0].event if calibration else None
    rows: List[Dict[str, Any]] = []
    missing_predictions = 0
    calibration_matches = 0

    for match in matches:
        if match.key in calibration_keys:
            calibration_matches += 1
            continue

        outcome = _actual_outcome(match.get_winner())
        if outcome is None:
            continue
        if match.epa_win_prob is None:
            missing_predictions += 1
            continue
        rows.append(
            {
                "event": match.event,
                "prob": min(1 - EPS, max(EPS, match.epa_win_prob)),
                "actual": outcome,
            }
        )

    return calibration_event, calibration_matches, missing_predictions, rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate FTC EPA winner predictions.")
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument("--min-event-matches", type=int, default=10)
    args = parser.parse_args()

    year = get_year(args.season)
    if year is None:
        raise SystemExit(f"No stored data for season {args.season}")

    matches = [
        match
        for match in get_matches(year=args.season)
        if match.status == MatchStatus.COMPLETED
        and match.red_score is not None
        and match.blue_score is not None
    ]
    (
        calibration_event,
        calibration_matches,
        missing_predictions,
        rows,
    ) = _evaluation_rows(matches)
    overall = _metrics(rows)

    event_rows: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        event_rows[row["event"]].append(row)
    eligible_events = [
        _metrics(event_matches)
        for event_matches in event_rows.values()
        if len(event_matches) >= args.min_event_matches
    ]

    print(f"FTC season {season_label(args.season)}")
    print(
        f"  completed={len(matches)} calibration_start_event={calibration_event} "
        f"calibration_matches={calibration_matches} missing_predictions={missing_predictions}"
    )
    print(
        f"  EPA n={overall['n']} decisive={overall['decisive_n']} ties={overall['ties']} "
        f"accuracy={overall['accuracy'] if overall['accuracy'] is not None else 'n/a'} "
        f"brier={overall.get('brier', float('nan')):.4f} "
        f"log_loss={overall.get('log_loss', float('nan')):.4f} "
        f"calibration_bias={overall.get('calibration_bias', float('nan')):+.4f}"
    )
    if eligible_events:
        event_accuracies = [
            e["accuracy"] for e in eligible_events if e["accuracy"] is not None
        ]
        print(
            f"  events (n >= {args.min_event_matches}): {len(eligible_events)} "
            f"median_accuracy={statistics.median(event_accuracies) if event_accuracies else float('nan'):.3f} "
            f"median_brier={statistics.median(e['brier'] for e in eligible_events):.4f}"
        )
    else:
        print(f"  no events have {args.min_event_matches} evaluated matches")


if __name__ == "__main__":
    main()
