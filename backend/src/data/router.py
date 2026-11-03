import time

import requests
from fastapi import APIRouter, BackgroundTasks

from src.constants import BACKEND_URL
from src.data.main import refresh_teams, reset_all_years, update_curr_year

data_router = APIRouter()
site_router = APIRouter()

_last_site_refresh = 0.0
SITE_REFRESH_SECONDS = 60


@data_router.get("/")
async def read_root():
    return {"name": "Data Router"}


@data_router.get("/reset_all_years")
async def reset_all_years_endpoint():
    reset_all_years()
    return {"status": "success"}


@data_router.get("/reset_curr_year")
async def reset_curr_year_endpoint():
    update_curr_year(partial=False)
    refresh_teams()
    return {"status": "success"}


@data_router.get("/update_curr_year")
async def update_curr_year_endpoint():
    update_curr_year(partial=True)
    return {"status": "success"}


@data_router.get("/refresh_teams")
async def refresh_teams_endpoint():
    result = refresh_teams()
    return {"status": "success", **result}


def update_curr_year_background():
    if not BACKEND_URL:
        raise RuntimeError(
            "Set BACKEND_URL before enabling background refresh in production"
        )
    requests.get(f"{BACKEND_URL}/v3/data/update_curr_year", timeout=600)


@site_router.get("/update_curr_year")
async def update_curr_year_site_endpoint(background_tasks: BackgroundTasks):
    # ponytail: no etags, so throttle instead of hitting FTCScout on every poll.
    global _last_site_refresh
    now = time.monotonic()
    if now - _last_site_refresh < SITE_REFRESH_SECONDS:
        return {"status": "skipped"}
    _last_site_refresh = now

    background_tasks.add_task(update_curr_year_background)
    return {"status": "backgrounded"}
