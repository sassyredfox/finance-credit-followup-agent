from __future__ import annotations

from pathlib import Path

from langchain_community.cache import SQLiteCache
from langchain.globals import set_llm_cache


def init_cache(cache_path: str = "database/langchain_cache.db") -> SQLiteCache:
    Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
    cache = SQLiteCache(database_path=cache_path)
    set_llm_cache(cache)
    return cache
