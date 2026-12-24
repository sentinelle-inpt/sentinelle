"""Lawful-collection guards (owner: P3).

- SSRF: the shared validator from sentinelle_contracts (same code as the backend, DQ-03)
- robots.txt: cached per site, checked before every page fetch
- rate limit: at most one request per domain every `min_interval` seconds
"""
from __future__ import annotations

import asyncio
import os
import time
import urllib.robotparser
from urllib.parse import urlparse

import httpx

from sentinelle_contracts import UnsafeURLError, validate_url  # noqa: F401  (re-exported)

USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "SentinelleBot/1.0 (+university project, INPT; contact: sentinelle-team@example.com)",
)


class RobotsCache:
    def __init__(self) -> None:
        self._cache: dict[str, urllib.robotparser.RobotFileParser] = {}

    async def can_fetch(self, url: str) -> bool:
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._cache:
            rp = urllib.robotparser.RobotFileParser()
            try:
                async with httpx.AsyncClient(timeout=10, headers={"User-Agent": USER_AGENT}) as c:
                    r = await c.get(origin + "/robots.txt")
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except httpx.HTTPError:
                rp.parse([])
            self._cache[origin] = rp
        return self._cache[origin].can_fetch(USER_AGENT, url)


class DomainRateLimiter:
    def __init__(self, min_interval: float | None = None) -> None:
        self.min_interval = float(os.getenv("RATE_LIMIT_SECONDS", "1.0")) if min_interval is None else min_interval
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def wait(self, url: str) -> None:
        host = urlparse(url).netloc
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            delta = time.monotonic() - self._last.get(host, 0)
            if delta < self.min_interval:
                await asyncio.sleep(self.min_interval - delta)
            self._last[host] = time.monotonic()
