"""Refresh current-season FTC data and recompute EPA for the Render cron job."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.constants import CURR_YEAR  # noqa: E402
from src.data.main import update_curr_year  # noqa: E402
from src.db.read import get_year  # noqa: E402


def main() -> None:
    if get_year(CURR_YEAR) is None:
        raise SystemExit(
            "Current season is not initialized. Run "
            "`python scripts/backfill_all_seasons.py --confirm-reset` first."
        )
    update_curr_year(partial=True)


if __name__ == "__main__":
    main()
