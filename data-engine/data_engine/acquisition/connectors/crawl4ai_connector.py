"""Crawl4AI connector — Playwright under the hood, CSS-schema extraction (no LLM cost).

Crawl4AI drives a real Chromium through Playwright, waits for JS, returns clean
HTML/Markdown, a screenshot and JSON rows from a CSS schema.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os

from crawl4ai import (AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig,
                      JsonCssExtractionStrategy)

from ..safety import USER_AGENT
from .base import BaseConnector, FetchResult

# No direct route around the guard: loopback included, and no peer-to-peer UDP from WebRTC.
PROXY_ARGS = ["--proxy-bypass-list=<-loopback>",
              "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


def _browser_config(proxy: str | None) -> BrowserConfig:
    kwargs = dict(headless=True, user_agent=USER_AGENT, verbose=False)
    if proxy:
        # "<-loopback>": Chromium normally skips the proxy for localhost, which would skip the guard
        kwargs.update(proxy_config={"server": proxy}, extra_args=PROXY_ARGS)
    # Use an installed Chrome instead of Playwright's bundled Chromium if asked
    # (e.g. BROWSER_CHANNEL=chrome). Leave empty for the default.
    channel = os.getenv("BROWSER_CHANNEL", "")
    if channel:
        kwargs.update(channel=channel, chrome_channel=channel)
    return BrowserConfig(**kwargs)


class Crawl4AIConnector(BaseConnector):
    name = "crawl4ai"

    def __init__(self, proxy: str | None = None) -> None:
        super().__init__(proxy)
        self._crawler: AsyncWebCrawler | None = None
        self._lock = asyncio.Lock()

    async def _get(self) -> AsyncWebCrawler:
        # Several tasks run in parallel: the lock makes sure only ONE browser is started
        # and shared, instead of each task starting (and closing) its own.
        async with self._lock:
            if self._crawler is None:
                crawler = AsyncWebCrawler(config=_browser_config(self.proxy))
                await crawler.start()
                self._crawler = crawler
        return self._crawler

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=True) -> FetchResult:
        try:
            crawler = await self._get()
            run_cfg = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                extraction_strategy=JsonCssExtractionStrategy(extraction_schema) if extraction_schema else None,
                wait_for=wait_for,
                screenshot=screenshot,
                page_timeout=30_000,
                check_robots_txt=False,   # we already check robots in our own guard (logged)
            )
            res = await crawler.arun(url=url, config=run_cfg)
            if not res.success:
                return FetchResult(url=url, ok=False, status_code=res.status_code, error=res.error_message)
            items = json.loads(res.extracted_content) if res.extracted_content else []
            shot = base64.b64decode(res.screenshot) if res.screenshot else None
            return FetchResult(url=url, ok=True, status_code=res.status_code, html=res.html or "",
                               items=items if isinstance(items, list) else [items], screenshot_png=shot,
                               final_url=res.redirected_url or url)
        except Exception as e:  # connectors never raise: the orchestrator decides
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")

    async def close(self) -> None:
        if self._crawler is not None:
            await self._crawler.close()
            self._crawler = None
