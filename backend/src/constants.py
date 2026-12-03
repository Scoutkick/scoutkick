import os
from typing import List, Optional

# GLOBAL

PROD = os.getenv("PROD", "False") == "True"

# 8001 emulates the data server locally. Production must set its own endpoint.
BACKEND_URL = os.getenv("BACKEND_URL", "" if PROD else "http://localhost:8001")


def database_url_for_env(prod: bool, database_url: Optional[str] = None) -> str:
    """Return a PostgreSQL SQLAlchemy URL; normalize Render's legacy prefix."""
    if database_url:
        if database_url.startswith("postgres://"):
            return database_url.replace("postgres://", "postgresql://", 1)
        return database_url
    if prod:
        raise RuntimeError("DATABASE_URL must be set in production")
    return "postgresql+psycopg2://root@localhost:5432/scoutkick"


CONN_STR = database_url_for_env(PROD, os.getenv("DATABASE_URL"))

# API

AUTH_KEY_BLACKLIST: List[str] = []

# CONFIG

# FTC seasons are labelled by their starting year (2025-2026 -> 2025).
CURR_YEAR = 2026
FIRST_SEASON = 2022

# MISC

EPS = 1e-6
