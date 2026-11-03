import os
from typing import List

# GLOBAL

PROD = os.getenv("PROD", "False") == "True"

# 8001 emulates the data server locally. Production must set its own endpoint.
BACKEND_URL = os.getenv("BACKEND_URL", "" if PROD else "http://localhost:8001")

# DB

CRDB_USER = os.getenv("CRDB_USER", "")
CRDB_PWD = os.getenv("CRDB_PWD", "")
CRDB_HOST = os.getenv("CRDB_HOST", "")

CONN_STR = os.getenv(
    "DATABASE_URL",
    (
        "cockroachdb://"
        + CRDB_USER
        + ":"
        + CRDB_PWD
        + "@"
        + CRDB_HOST
        + "/scoutkick?sslmode=verify-full&sslrootcert=root.crt"
    )
    if PROD
    else "cockroachdb://root@localhost:26257/scoutkick?sslmode=disable",
)

# API

AUTH_KEY_BLACKLIST: List[str] = []

# CONFIG

# FTC seasons are labelled by their starting year (2025-2026 -> 2025).
CURR_YEAR = 2026
FIRST_SEASON = 2022

# MISC

EPS = 1e-6
