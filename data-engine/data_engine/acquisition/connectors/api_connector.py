"""API connector — for official JSON APIs (YouTube Data API, Reddit API, public data portals...).

The source's `extraction_schema` describes where the items are and which fields to keep:

    "extraction_schema": {
        "params":  {"q": "Galaxy S26", "key": "${YOUTUBE_API_KEY}"},   # query string
        "headers": {"Authorization": "Bearer ${SOME_TOKEN}"},          # optional
        "items_path": "items",                                         # "" if the JSON is a list
        "fields": {"title": "snippet.title", "date": "snippet.publishedAt"}
    }

`${NAME}` is replaced by the environment variable NAME (put keys in .env, never in the JSON).
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from ..safety import USER_AGENT
from .base import BaseConnector, FetchResult

_ENV = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV.sub(lambda m: os.getenv(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    return value


def get_path(data: Any, path: str) -> Any:
    """'snippet.thumbnails.default.url' or 'items.0.id' -> value (None if missing)."""
    if not path:
        return data
    for part in path.split("."):
        if isinstance(data, list) and part.isdigit():
            data = data[int(part)] if int(part) < len(data) else None
        elif isinstance(data, dict):
            data = data.get(part)
        else:
            return None
    return data


class ApiConnector(BaseConnector):
    name = "api"

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=False) -> FetchResult:
        schema = _expand(extraction_schema or {})
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=False,
                                         headers={"User-Agent": USER_AGENT, **schema.get("headers", {})}) as c:
                r = await c.get(url, params=schema.get("params"))
            if r.status_code >= 400:
                return FetchResult(url=url, ok=False, status_code=r.status_code,
                                   error=f"HTTP {r.status_code}: {r.text[:200]}")
            data = r.json()
            items = get_path(data, schema.get("items_path", "")) or []
            if isinstance(items, dict):
                items = [items]
            fields = schema.get("fields")
            rows = [{name: get_path(it, path) for name, path in fields.items()} if fields else it for it in items]
            return FetchResult(url=url, ok=True, status_code=r.status_code,
                               html=json.dumps(data, ensure_ascii=False, indent=2), items=rows)
        except Exception as e:
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")
