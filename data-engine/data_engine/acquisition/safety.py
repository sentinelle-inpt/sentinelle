"""Lawful-collection rules.

- SSRF: see egress.py (every connection) and sentinelle_contracts.url_safety (the policy)
- robots.txt: read once per site and run. Missing file = allowed; unreadable file = NOT allowed.
- rate limit: one request per domain every `min_interval` seconds, or the site's Crawl-delay if longer
"""
from __future__ import annotations

import asyncio
import os
import time
import urllib.robotparser
from urllib.parse import urlparse

import httpx

USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "SentinelleBot/2.0 (+competitive intelligence; set SCRAPER_USER_AGENT with your contact)",
)
MAX_CRAWL_DELAY = 60.0


class RobotsCache:
    def __init__(self, proxy: str | None = None) -> None:
        self._proxy = proxy
        self._cache: dict[str, tuple[urllib.robotparser.RobotFileParser | None, str]] = {}

    async def _load(self, origin: str) -> tuple[urllib.robotparser.RobotFileParser | None, str]:
        try:
            async with httpx.AsyncClient(timeout=10, headers={"User-Agent": USER_AGENT}, proxy=self._proxy,
                                         trust_env=False, follow_redirects=True, max_redirects=5) as c:
                r = await c.get(origin + "/robots.txt")
        except httpx.HTTPError as e:
            return None, f"robots.txt could not be read ({type(e).__name__})"
        rp = urllib.robotparser.RobotFileParser()
        if r.status_code == 200:
            rp.parse(r.text.splitlines())
        elif r.status_code in (401, 403) or r.status_code == 429 or r.status_code >= 500:
            return None, f"robots.txt could not be read (HTTP {r.status_code})"
        else:                                   # 404 and similar: the site states no rules
            rp.parse([])
        return rp, ""

    async def check(self, url: str) -> str | None:
        """None if the page may be fetched, else the reason it may not."""
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._cache:
            self._cache[origin] = await self._load(origin)
        rp, problem = self._cache[origin]
        if rp is None:
            return problem
        return None if rp.can_fetch(USER_AGENT, url) else "disallowed by robots.txt"

    def crawl_delay(self, url: str) -> float:
        p = urlparse(url)
        rp = self._cache.get(f"{p.scheme}://{p.netloc}", (None, ""))[0]
        delay = rp.crawl_delay(USER_AGENT) if rp else None
        return min(float(delay or 0), MAX_CRAWL_DELAY)


class DomainRateLimiter:
    def __init__(self, min_interval: float | None = None) -> None:
        self.min_interval = float(os.getenv("RATE_LIMIT_SECONDS", "1.0")) if min_interval is None else min_interval
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def wait(self, url: str, crawl_delay: float = 0.0) -> None:
        host = urlparse(url).netloc
        interval = max(self.min_interval, crawl_delay)
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            last = self._last.get(host)
            if last is not None and (remaining := last + interval - time.monotonic()) > 0:
                await asyncio.sleep(remaining)
            self._last[host] = time.monotonic()
