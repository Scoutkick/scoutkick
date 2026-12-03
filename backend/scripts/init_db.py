"""Create missing database tables without dropping existing data.

Run once for a fresh database:
    python scripts/init_db.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import ORM models so they are registered in Base.metadata before create_all.
from src.db import models  # noqa: E402,F401
from src.db.main import create_schema  # noqa: E402


if __name__ == "__main__":
    create_schema()
    print("Database schema is ready.")
