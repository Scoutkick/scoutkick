import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException

from src.constants import PROD


def data_api_key_for_env(prod: bool, configured_key: Optional[str]) -> str:
    if configured_key:
        return configured_key
    if prod:
        raise RuntimeError("DATA_API_KEY must be set in production")
    return "local-dev-data-key"


DATA_API_KEY = data_api_key_for_env(PROD, os.getenv("DATA_API_KEY"))


def require_data_api_key(
    x_data_api_key: Optional[str] = Header(default=None, alias="X-Data-API-Key"),
) -> None:
    if not x_data_api_key or not hmac.compare_digest(x_data_api_key, DATA_API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing data API key")
