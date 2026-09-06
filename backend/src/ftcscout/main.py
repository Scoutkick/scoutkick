import os
from typing import Any

from requests import Session

from src.tba.utils import dump_cache, load_cache

read_prefix = "https://api.ftcscout.org/rest/v1"

session = Session()
session.headers.update({"Accept": "application/json"})


def _cache_path(url: str) -> str:
    safe = url.replace("?", "_").replace("&", "_")
    return "cache" + safe


def _get_ftcscout(url: str) -> Any:
    response = session.get(read_prefix + url)
    if response.status_code == 200:
        return response.json()
    return False


def get_ftcscout(url: str, cache: bool = True) -> Any:
    path = _cache_path(url)
    if cache and os.path.exists(path + "/data.p"):
        return load_cache(path)

    data = _get_ftcscout(url)
    if type(data) is not bool:
        dump_cache(path, data)
    return data
