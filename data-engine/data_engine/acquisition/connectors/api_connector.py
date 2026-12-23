"""API connector — for official JSON APIs (YouTube Data API, Reddit API, public data portals...).

The source's `extraction_schema` describes where the items are and which fields to keep:

    "extraction_schema": {
        "params":  {"q": "Galaxy S26", "key": "${SOURCE_KEY_YOUTUBE}"},   # query string
        "headers": {"Authorization": "Bearer ${SOURCE_KEY_OTHER}"},          # optional
        "items_path": "items",                                         # "" if the JSON is a list
        "fields": {"title": "snippet.title", "date": "snippet.publishedAt"}
    }

Keys never go in the JSON. The operator puts them in .env, each bound to the ONE host that may receive it:

    SOURCE_KEY_YOUTUBE=www.googleapis.com|the-key

Keys that users store in the application are written ${credential.NAME}. They are bound to a host in the same way.

Any other `${NAME}` is refused: users write this schema, so it must not be able to read server secrets.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from ..safety import USER_AGENT
from .base import BaseConnector, FetchResult

_REF = re.compile(r"\$\{([^}]*)\}")
KEY_PREFIX = "SOURCE_KEY_"


class CredentialError(ValueError):
    pass


def _key(name: str, host: str, stored: dict[str, tuple[str, str]]) -> str:
    if name.startswith("credential."):
        bound, value = stored.get(name[11:], ("", ""))
        if not value:
            raise CredentialError(f"credential '{name[11:]}' does not exist")
        if bound.lower() != host.lower():
            raise CredentialError(f"credential '{name[11:]}' may not be sent to {host}")
        return value
    if not name.startswith(KEY_PREFIX):
        raise CredentialError(f"${{{name}}} is not a source key (names start with {KEY_PREFIX})")
    bound_host, sep, value = os.getenv(name, "").partition("|")
    if not sep or not value:
        raise CredentialError(f"source key {name} is not configured")
    if bound_host.strip().lower() != host.lower():
        raise CredentialError(f"source key {name} may not be sent to {host}")
    return value.strip()


def _expand(value: Any, host: str, stored: dict[str, tuple[str, str]]) -> Any:
    if isinstance(value, str):
        return _REF.sub(lambda m: _key(m.group(1), host, stored), value)
    if isinstance(value, dict):
        return {k: _expand(v, host, stored) for k, v in value.items()}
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

    def __init__(self, proxy: str | None = None, stored: dict[str, tuple[str, str]] | None = None) -> None:
        super().__init__(proxy)
        self.stored = stored or {}

    def _hide(self, text: str) -> str:
        """An API may echo the key it received: never store it."""
        for _, value in self.stored.values():
            text = text.replace(value, "[key]") if len(value) > 5 else text
        return text

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=False) -> FetchResult:
        schema = extraction_schema or {}
        try:
            host = urlparse(url).hostname or ""
            raw = (schema.get("headers") or {}, schema.get("params"))
            headers, params = _expand(raw[0], host, self.stored), _expand(raw[1], host, self.stored)
            if (headers, params) != raw and urlparse(url).scheme != "https":
                raise CredentialError("source keys are only sent over https")
            async with httpx.AsyncClient(timeout=30, follow_redirects=False, proxy=self.proxy, trust_env=False,
                                         headers={"User-Agent": USER_AGENT, **headers}) as c:
                r = await c.get(url, params=params)
            if r.status_code >= 400:
                return FetchResult(url=url, ok=False, status_code=r.status_code,
                                   error=self._hide(f"HTTP {r.status_code}: {r.text}")[:220])
            data = json.loads(self._hide(r.text))
            items = get_path(data, schema.get("items_path", "")) or []
            if isinstance(items, dict):
                items = [items]
            fields = schema.get("fields")
            rows = [{name: get_path(it, path) for name, path in fields.items()} if fields else it for it in items]
            return FetchResult(url=url, ok=True, status_code=r.status_code,
                               html=json.dumps(data, ensure_ascii=False, indent=2), items=rows)
        except Exception as e:
            return FetchResult(url=url, ok=False, error=self._hide(f"{type(e).__name__}: {e}"))
