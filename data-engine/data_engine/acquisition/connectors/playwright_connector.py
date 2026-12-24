"""Plain Playwright connector — fallback when Crawl4AI fails, and the place to add
page interactions (click "load more", pick a country selector, scroll...).
Uses the same CSS schema format as Crawl4AI so both are interchangeable.
"""
from __future__ import annotations

import os

from playwright.async_api import async_playwright

from ..safety import USER_AGENT
from .base import BaseConnector, FetchResult
from .crawl4ai_connector import PROXY_ARGS


async def _extract(page, schema: dict) -> list[dict]:
    rows = []
    for el in await page.query_selector_all(schema["baseSelector"]):
        row = {}
        for f in schema.get("baseFields", []):          # attributes of the card itself
            row[f["name"]] = await el.get_attribute(f["attribute"])
        for f in schema.get("fields", []):
            target = await el.query_selector(f["selector"]) if f.get("selector") else el
            if target is None:
                row[f["name"]] = None
            elif f.get("type") == "attribute":
                row[f["name"]] = await target.get_attribute(f["attribute"])
            else:
                row[f["name"]] = (await target.inner_text()).strip()
        rows.append(row)
    return rows


class PlaywrightConnector(BaseConnector):
    name = "playwright"

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=True) -> FetchResult:
        try:
            async with async_playwright() as p:
                channel = os.getenv("BROWSER_CHANNEL") or None
                browser = await p.chromium.launch(
                    headless=True, channel=channel, args=PROXY_ARGS if self.proxy else [],
                    proxy={"server": self.proxy, "bypass": "<-loopback>"} if self.proxy else None)
                page = await browser.new_page(user_agent=USER_AGENT)
                resp = await page.goto(url, wait_until="networkidle", timeout=30_000)
                if wait_for and wait_for.startswith("css:"):
                    await page.wait_for_selector(wait_for[4:], timeout=15_000)
                items = await _extract(page, extraction_schema) if extraction_schema else []
                shot = await page.screenshot(full_page=True) if screenshot else None
                html, page_url = await page.content(), page.url
                await browser.close()
                return FetchResult(url=url, ok=True, status_code=resp.status if resp else None,
                                   html=html, items=items, screenshot_png=shot, final_url=page_url)
        except Exception as e:
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")
