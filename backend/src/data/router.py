from fastapi import APIRouter, Depends

from src.data.auth import require_data_api_key
from src.data.main import refresh_teams, update_curr_year

data_router = APIRouter(dependencies=[Depends(require_data_api_key)])


@data_router.get("/")
async def read_root():
    return {"name": "Data Router"}


@data_router.post("/reset_curr_year")
async def reset_curr_year_endpoint():
    update_curr_year(partial=False)
    refresh_teams()
    return {"status": "success"}


@data_router.post("/update_curr_year")
async def update_curr_year_endpoint():
    update_curr_year(partial=True)
    return {"status": "success"}


@data_router.post("/refresh_teams")
async def refresh_teams_endpoint():
    result = refresh_teams()
    return {"status": "success", **result}
