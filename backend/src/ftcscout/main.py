import os
import pickle
from typing import Any

from requests import Session

from src.ftcscout.constants import READ_PREFIX


def dump_cache(path: str, data: Any) -> None:
    try:
        if not os.path.exists(path):
            os.makedirs(path)
        with open(path + "/data.p", "wb") as f:
            pickle.dump(data, f)
    except OSError:
        pass


def load_cache(path: str) -> Any:
    with open(path + "/data.p", "rb") as f:
        return pickle.load(f)


session = Session()
session.headers.update({"Accept": "application/json"})


def _cache_path(url: str) -> str:
    safe = url.replace("?", "_").replace("&", "_")
    return "cache" + safe


def _get_ftcscout(url: str) -> Any:
    response = session.get(READ_PREFIX + url, timeout=60)
    response.raise_for_status()
    return response.json()


def get_ftcscout(url: str, cache: bool = True) -> Any:
    path = _cache_path(url)
    if cache and os.path.exists(path + "/data.p"):
        return load_cache(path)

    data = _get_ftcscout(url)
    dump_cache(path, data)
    return data
