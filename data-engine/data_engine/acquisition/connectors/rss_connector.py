"""RSS/Atom connector — news sites, blogs, Google News searches, YouTube channel feeds...

No schema needed: every feed entry becomes one record with title, link, published,
summary and source. Optional: "extraction_schema": {"max_items": 30}.
"""
from __future__ import annotations

import feedparser
import httpx

from ..safety import USER_AGENT
from .base import BaseConnector, FetchResult


class RssConnector(BaseConnector):
    name = "rss"

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=False) -> FetchResult:
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True, proxy=self.proxy, trust_env=False,
                                         headers={"User-Agent": USER_AGENT}) as c:
                r = await c.get(url)
            if r.status_code >= 400:
                return FetchResult(url=url, ok=False, status_code=r.status_code, error=f"HTTP {r.status_code}")
            feed = feedparser.parse(r.content)
            if feed.bozo and not feed.entries:
                return FetchResult(url=url, ok=False, status_code=r.status_code, error=f"not a valid feed: {feed.bozo_exception}")
            limit = (extraction_schema or {}).get("max_items", 50)
            rows = [{
                "title": e.get("title"),
                "link": e.get("link"),
                "published": e.get("published") or e.get("updated"),
                "summary": (e.get("summary") or "")[:500],
                "source": (e.get("source") or {}).get("title") or feed.feed.get("title"),
            } for e in feed.entries[:limit]]
            return FetchResult(url=url, ok=True, status_code=r.status_code, html=r.text, items=rows,
                               final_url=str(r.url))
        except Exception as e:
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")
