"""Firecrawl connector — hosted scraping and multi-page crawling (optional).

Used for public pages when FIRECRAWL_API_KEY is set. Firecrawl renders the page on its own servers;
the CSS schema is then applied here, so it is the same format as Crawl4AI and Playwright.

To collect several pages of a site, add a "crawl" key to the source's extraction schema:

    {"baseSelector": "...", "fields": [...],
     "crawl": {"limit": 5, "include_paths": ["catalogue/page-.*"], "exclude_paths": []}}

The site is read at its Crawl-delay, or one page per second. Paths are regular expressions. Each page costs 1 credit; FIRECRAWL_MAX_PAGES (default 10) caps `limit`.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import httpx
from crawl4ai import JsonCssExtractionStrategy

from .base import BaseConnector, FetchResult

API = "https://api.firecrawl.dev/v2"
CRAWL_TIMEOUT, POLL_SECONDS = 300, 3


def firecrawl_enabled(url: str) -> bool:
    """Firecrawl runs on the Internet: it cannot reach the local demo shops (SSRF_ALLOW_HOSTS)."""
    local = {h.strip().lower() for h in os.getenv("SSRF_ALLOW_HOSTS", "").split(",")}
    return bool(os.getenv("FIRECRAWL_API_KEY", "").strip()) and (urlparse(url).hostname or "") not in local


def split_schema(schema: dict | None) -> tuple[dict | None, dict | None]:
    """Page schema -> (CSS schema or None, crawl options or None)."""
    css = {k: v for k, v in (schema or {}).items() if k != "crawl"}
    crawl = (schema or {}).get("crawl")
    if crawl is True:                                       # "crawl": true -> default options
        crawl = {}
    return (css if css.get("baseSelector") else None), (crawl if isinstance(crawl, dict) else None)


class FirecrawlConnector(BaseConnector):
    name = "firecrawl"

    def __init__(self, proxy: str | None = None, crawl_delay: Callable[[str], float] = lambda url: 0.0) -> None:
        super().__init__(proxy)
        self._crawl_delay = crawl_delay

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=True) -> FetchResult:
        css, crawl = split_schema(extraction_schema)
        options: dict[str, Any] = {
            "formats": ["rawHtml", *([{"type": "screenshot", "fullPage": True}] if screenshot else [])],
            "onlyMainContent": False,
            "maxAge": 0,            # never a cached copy: price monitoring needs today's page
            "proxy": "basic",       # never the anti-bot proxies: a site that refuses us is reported as failed
        }
        if wait_for and wait_for.startswith("css:"):
            options["waitFor"] = wait_for[4:]
        try:
            headers = {"Authorization": f"Bearer {os.environ['FIRECRAWL_API_KEY'].strip()}"}
            async with httpx.AsyncClient(base_url=API, headers=headers, timeout=90, proxy=self.proxy, trust_env=False) as api:
                if crawl is None:
                    data = (await self._call(api, "POST", "/scrape", {"url": url, **options}))["data"]
                    return await self._page(data, css, url)
                docs = await self._crawl(api, url, crawl, options)
            pages = await asyncio.gather(*(self._page(d, css) for d in docs))
            good = [p for p in pages if p.ok]
            if not good:
                return FetchResult(url=url, ok=False, error=pages[0].error if pages else "the crawl returned no page")
            return FetchResult(url=url, ok=True, status_code=good[0].status_code, html=good[0].html, pages=good)
        except Exception as e:  # connectors never raise: the orchestrator decides
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")

    async def _call(self, api: httpx.AsyncClient, method: str, path: str, body: dict | None = None) -> dict:
        r = await api.request(method, path, json=body)
        if r.status_code >= 400:
            raise RuntimeError(f"Firecrawl HTTP {r.status_code}: {r.text[:200]}")
        return r.json()

    async def _crawl(self, api: httpx.AsyncClient, url: str, crawl: dict, options: dict) -> list[dict]:
        cap = int(os.getenv("FIRECRAWL_MAX_PAGES") or 10)
        limit = max(1, min(int(crawl.get("limit", cap)), cap))
        body = {"url": url, "limit": limit, "delay": max(1.0, self._crawl_delay(url)), "scrapeOptions": options}
        if include := crawl.get("include_paths"):
            # the start page must match too, and the wanted pages are often its siblings
            body |= {"includePaths": [f"^{re.escape(urlparse(url).path or '/')}$", *include],
                     "crawlEntireDomain": True}
        if exclude := crawl.get("exclude_paths"):
            body["excludePaths"] = exclude
        job = f"/crawl/{(await self._call(api, 'POST', '/crawl', body))['id']}"
        deadline = time.monotonic() + CRAWL_TIMEOUT
        while (state := await self._call(api, "GET", job))["status"] not in ("completed", "failed", "cancelled"):
            if time.monotonic() > deadline:
                await self._call(api, "DELETE", job)            # stop spending credits
                raise TimeoutError(f"crawl not finished after {CRAWL_TIMEOUT} s")
            await asyncio.sleep(POLL_SECONDS)
        if state["status"] != "completed":
            raise RuntimeError(f"crawl {state['status']}")
        docs = list(state.get("data") or [])
        while (following := state.get("next")) and len(docs) < limit:   # big results come in parts
            if not following.startswith(API + "/"):                     # the key only goes to Firecrawl
                break
            state = await self._call(api, "GET", following)
            docs += state.get("data") or []
        return docs[:limit]

    async def _page(self, doc: dict, css: dict | None, url: str | None = None) -> FetchResult:
        meta, html = doc.get("metadata") or {}, doc.get("rawHtml") or ""
        final = meta.get("url") or meta.get("sourceURL") or url or ""
        url = url or final
        status = meta.get("statusCode")
        if status and status >= 400:
            return FetchResult(url=url, ok=False, status_code=status, error=f"HTTP {status} from the site")
        items = JsonCssExtractionStrategy(css).extract(url, html) if css else []
        if isinstance(items, str):
            items = json.loads(items)
        return FetchResult(url=url, ok=True, status_code=status, html=html, items=items, final_url=final,
                           screenshot_png=await self._screenshot(doc.get("screenshot")))

    async def _screenshot(self, link: str | None) -> bytes | None:
        """Firecrawl deletes screenshots after 24 h: keep our own copy. A missing one is not an error."""
        if not link:
            return None
        try:
            async with httpx.AsyncClient(timeout=30, proxy=self.proxy, trust_env=False) as c:   # no API key sent to the file host
                r = await c.get(link)
            return r.content if r.status_code == 200 else None
        except httpx.HTTPError:
            return None
