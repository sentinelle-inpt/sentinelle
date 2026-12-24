"""Firecrawl connector: no network and no credits, the API is faked."""
from uuid import uuid4

import pytest

from sentinelle_contracts import SourceSpec, TaskStatus
from data_engine.acquisition import agent, run_acquisition
from data_engine.acquisition.connectors.base import FetchResult
from data_engine.acquisition.connectors.crawl4ai_connector import Crawl4AIConnector
from data_engine.acquisition.connectors.firecrawl_connector import (FirecrawlConnector, firecrawl_enabled,
                                                                    split_schema)
from data_engine.common.storage import LocalStorage

SITE = "https://shop.test"
CSS = {"baseSelector": "div.p", "fields": [{"name": "product_name", "selector": "h2", "type": "text"},
                                           {"name": "price_raw", "selector": "b", "type": "text"}]}


def doc(path, name, status=200):
    return {"rawHtml": f"<html><body><div class='p'><h2>{name}</h2><b>100 MAD</b></div></body></html>",
            "metadata": {"url": SITE + path, "statusCode": status}}


@pytest.fixture
def run(monkeypatch, tmp_path):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test")
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0")
    for name in ("LLM_PROVIDER", "SSRF_ALLOW_HOSTS", "FIRECRAWL_MAX_PAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(agent, "validate_url", lambda url: url)          # shop.test does not exist

    async def check(self, url):
        return "disallowed by robots.txt" if "/private" in url else None
    monkeypatch.setattr(agent.RobotsCache, "check", check)
    monkeypatch.setattr(agent.RobotsCache, "crawl_delay", lambda self, url: 4.0)

    def go(schema, answers, path="/"):
        calls = []

        async def call(self, api, method, url, body=None):
            calls.append((method, url, body))
            answer = answers[(method, url)]
            if isinstance(answer, Exception):
                raise answer
            return answer
        monkeypatch.setattr(FirecrawlConnector, "_call", call)
        out = run_acquisition([SourceSpec(source_id=uuid4(), name="Shop", url=SITE + path, extraction_schema=schema)],
                              execution_id=uuid4(), project_id=uuid4(), config_version=1,
                              storage=LocalStorage(tmp_path))
        return out, calls
    return go


def test_used_only_for_public_pages_with_a_key(monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "demo-sites,127.0.0.1")
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    assert not firecrawl_enabled("https://shop.test/")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test")
    assert firecrawl_enabled("https://shop.test/")
    assert not firecrawl_enabled("http://demo-sites/novatel.html")


def test_split_schema():
    assert split_schema(None) == (None, None)
    assert split_schema(CSS) == (CSS, None)
    assert split_schema({**CSS, "crawl": {"limit": 3}}) == (CSS, {"limit": 3})
    assert split_schema({"crawl": True}) == (None, {})
    assert split_schema({"crawl": {}}) == (None, {})
    assert split_schema({**CSS, "crawl": False}) == (CSS, None)


def test_scrape_one_page(run):
    out, calls = run(CSS, {("POST", "/scrape"): {"data": doc("/", "Galaxy S26")}})
    assert out.tasks[0].status == TaskStatus.SUCCEEDED and out.tasks[0].connector == "firecrawl"
    assert out.records[0].fields == {"product_name": "Galaxy S26", "price_raw": "100 MAD"}
    body = calls[0][2]
    assert body["proxy"] == "basic" and body["maxAge"] == 0      # no anti-bot proxy, no cached page


def test_crawl_keeps_the_page_of_each_record(run, tmp_path):
    pages = [doc("/shop", "A"), doc("/shop/2", "B"), doc("/private/3", "C"), doc("/shop/4", "D", status=404)]
    out, calls = run({**CSS, "crawl": {"limit": 500, "include_paths": ["shop/.*"]}},
                     {("POST", "/crawl"): {"id": "j1"},
                      ("GET", "/crawl/j1"): {"status": "completed", "data": pages}}, path="/shop")
    body = calls[0][2]
    assert body["limit"] == 10                                   # capped by FIRECRAWL_MAX_PAGES
    assert body["delay"] == 4.0                                  # the site's own Crawl-delay
    assert body["includePaths"] == ["^/shop$", "shop/.*"]
    assert {(r.fields["product_name"], r.source_url) for r in out.records} == \
        {("A", f"{SITE}/shop"), ("B", f"{SITE}/shop/2")}         # robots.txt page and 404 dropped
    assert len({r.raw_storage_key for r in out.records}) == 2
    assert all((tmp_path / r.raw_storage_key).exists() for r in out.records)
    assert any("/private/3" in n and "robots.txt" in n for n in out.tasks[0].notes)


def test_falls_back_to_the_local_browser(run, monkeypatch):
    seen = {}

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=True):
        seen["schema"] = extraction_schema
        return FetchResult(url=url, ok=True, status_code=200, html="x", items=[{"product_name": "A"}])
    monkeypatch.setattr(Crawl4AIConnector, "fetch", fetch)
    out, _ = run({**CSS, "crawl": True}, {("POST", "/crawl"): RuntimeError("Firecrawl HTTP 402: no credits")})
    task = out.tasks[0]
    assert task.status == TaskStatus.SUCCEEDED and task.connector == "crawl4ai"
    assert seen["schema"] == CSS
    assert any("402" in n for n in task.notes) and any("only the first page" in n for n in task.notes)


def test_redirect_to_a_forbidden_page_is_discarded(run):
    out, _ = run(CSS, {("POST", "/scrape"): {"data": doc("/private/x", "Secret")}})
    assert out.tasks[0].status == TaskStatus.SKIPPED and not out.records
