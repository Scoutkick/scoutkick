from fastapi import APIRouter, Depends

from src.data.auth import require_data_api_key
from src.data.main import refresh_teams, reset_all_years, update_curr_year

data_router = APIRouter(dependencies=[Depends(require_data_api_key)])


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
