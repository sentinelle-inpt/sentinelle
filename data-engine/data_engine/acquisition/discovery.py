"""Looking at candidate addresses before anyone approves them: allowed by robots.txt? reachable? page or feed?

Same rules as collection: egress guard, robots.txt, one request per site at a time. Nothing is stored.
"""
from __future__ import annotations

import asyncio
import re
from typing import Literal, Optional
from urllib.parse import urljoin, urlparse

import httpx
from defusedxml import ElementTree
from pydantic import BaseModel, Field

from sentinelle_contracts import UnsafeURLError, validate_url

from .egress import EgressGuard
from .safety import USER_AGENT, DomainRateLimiter, RobotsCache

MAX_BYTES = 1_500_000
Kind = Literal["page", "feed", "sitemap", "json", "other"]


class Probe(BaseModel):
    url: str
    final_url: Optional[str] = None
    robots: Literal["allowed", "blocked", "unsafe"] = "allowed"
    reachable: bool = False
    status_code: Optional[int] = None
    kind: Kind = "other"
    title: str = ""
    note: str = ""
    feeds: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)          # of a sitemap

    @property
    def usable(self) -> bool:
        return self.robots == "allowed" and self.reachable


def _kind(content_type: str, text: str) -> Kind:
    head = text[:600].lower()
    if "<urlset" in head or "<sitemapindex" in head:
        return "sitemap"
    if "<rss" in head or "<feed" in head or "<rdf" in head:
        return "feed"
    if "json" in content_type:
        return "json"
    return "page" if "html" in content_type or "<html" in head or "<!doctype html" in head else "other"


def sitemap_links(xml: str, limit: int = 500) -> list[str]:
    try:
        root = ElementTree.fromstring(xml)                  # defusedxml: no entity bombs
    except Exception:
        return []
    return [e.text.strip() for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "loc" and e.text][:limit]


async def _get(client: httpx.AsyncClient, url: str) -> tuple[httpx.Response, str]:
    async with client.stream("GET", url) as r:
        body = b""
        async for part in r.aiter_bytes():
            body += part
            if len(body) >= MAX_BYTES:
                break
        return r, body[:MAX_BYTES].decode(r.encoding or "utf-8", "replace")


async def probe_async(urls: list[str], concurrency: int = 4) -> list[Probe]:
    async with EgressGuard() as egress:
        robots, limiter, gate = RobotsCache(egress.url), DomainRateLimiter(), asyncio.Semaphore(concurrency)
        async with httpx.AsyncClient(timeout=20, proxy=egress.url, trust_env=False, follow_redirects=True, max_redirects=5,
                                     headers={"User-Agent": USER_AGENT}) as client:
            async def one(url: str) -> Probe:
                async with gate:
                    try:
                        validate_url(url)
                    except UnsafeURLError as e:
                        return Probe(url=url, robots="unsafe", note=str(e))
                    if why := await robots.check(url):
                        return Probe(url=url, robots="blocked", note=why)
                    await limiter.wait(url, robots.crawl_delay(url))
                    try:
                        r, text = await _get(client, url)
                    except (httpx.HTTPError, LookupError) as e:
                        return Probe(url=url, note=f"not reachable ({type(e).__name__})")
                    final = str(r.url)
                    if final != url and (why := await robots.check(final)):
                        return Probe(url=url, final_url=final, robots="blocked", note=f"redirects to a page that is {why}")
                    if r.status_code >= 400:
                        return Probe(url=url, final_url=final, status_code=r.status_code, note=f"HTTP {r.status_code}")
                    kind = _kind(r.headers.get("content-type", ""), text)
                    title = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
                    feeds = [urljoin(final, h) for tag in re.findall(r"<link\b[^>]*>", text, re.I)
                             if re.search(r"application/(rss|atom)\+xml", tag, re.I)
                             for h in re.findall(r"href=[\"']([^\"']+)", tag, re.I)][:5] if kind == "page" else []
                    return Probe(url=url, final_url=final, reachable=True, status_code=r.status_code, kind=kind, feeds=feeds,
                                 title=re.sub(r"\s+", " ", title.group(1)).strip()[:200] if title else "",
                                 links=sitemap_links(text) if kind == "sitemap" else [])
            return list(await asyncio.gather(*(one(u) for u in dict.fromkeys(urls))))


def probe(urls: list[str]) -> list[Probe]:
    return asyncio.run(probe_async(urls))


def site_of(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"
