"""One-off destructive historical backfill; run manually, never as a cron job."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.main import reset_all_years  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-reset",
        action="store_true",
        help="confirm that the existing Scoutkick database will be dropped/rebuilt",
    )
    args = parser.parse_args()
    if not args.confirm_reset:
        parser.error("this operation drops/rebuilds all tables; pass --confirm-reset")
    reset_all_years()


if __name__ == "__main__":
    main()
