"""M3 — acquisition tests. Runs the 5-agent workflow on the local fictional sites.
Needs a headless browser: `playwright install chromium` (or BROWSER_CHANNEL=chrome)."""
import json
from uuid import uuid4

import pytest

from sentinelle_contracts import SourceSpec, SourceType, TaskStatus
from data_engine.acquisition import llm, run_acquisition
from data_engine.acquisition.connectors.base import FetchResult
from data_engine.acquisition.connectors.crawl4ai_connector import Crawl4AIConnector
from data_engine.common.storage import LocalStorage

PRODUCT = {"baseSelector": "div.product", "fields": [
    {"name": "product_name", "selector": "h2.title", "type": "text"},
    {"name": "price_raw", "selector": "p.price", "type": "text"},
    {"name": "availability", "selector": "p.stock", "type": "text"}]}
ATLAS = {"baseSelector": "div.offer", "fields": [
    {"name": "product_name", "selector": "span.name", "type": "text"},
    {"name": "price_raw", "selector": "b.amount", "type": "text"},
    {"name": "availability", "selector": "em.availability", "type": "text"}]}


@pytest.mark.browser
def test_full_acquisition(demo_site, tmp_path, monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "127.0.0.1")        # demo only
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0.2")
    src = lambda name, path, t=SourceType.STATIC_PAGE, schema=None, wait=None: SourceSpec(  # noqa: E731
        source_id=uuid4(), name=name, url=f"{demo_site}{path}", source_type=t, competitor=name,
        extraction_schema=schema, wait_for=wait)
    sources = [
        src("NovaTel", "/novatel.html", schema=PRODUCT),
        src("AtlasMobile", "/atlasmobile.html", SourceType.DYNAMIC_PAGE, ATLAS, "css:div.offer"),
        src("Feed", "/news.xml", SourceType.RSS_FEED),
        src("Private", "/private/internal-prices.html"),
        SourceSpec(source_id=uuid4(), name="Metadata", url="http://169.254.169.254/latest/meta-data/"),
    ]
    out = run_acquisition(sources, execution_id=uuid4(), project_id=uuid4(), config_version=1,
                          storage=LocalStorage(tmp_path))
    status = {t.source_name: t.status for t in out.tasks}
    assert status["NovaTel"] == TaskStatus.SUCCEEDED
    assert status["AtlasMobile"] == TaskStatus.SUCCEEDED        # JavaScript page rendered
    assert status["Feed"] == TaskStatus.SUCCEEDED
    assert status["Private"] == TaskStatus.SKIPPED              # robots.txt
    assert status["Metadata"] == TaskStatus.SKIPPED             # SSRF
    assert len(out.records) == 4 + 4 + 8              # NovaTel, AtlasMobile, 8 news items
    assert all((tmp_path / r.raw_storage_key).exists() for r in out.records)


def test_llm_schema_only_for_allowed_sources(demo_site, tmp_path, monkeypatch):
    """With an LLM configured, a page is never opened (nor sent to the LLM) before the guard allows it."""
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "127.0.0.1")
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0")
    monkeypatch.setenv("LLM_PROVIDER", "gemini/test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    opened, sent = [], []

    async def fetch(self, url, *, extraction_schema=None, wait_for=None, screenshot=True):
        opened.append(url)
        items = [{"product_name": "Galaxy S26"}] if extraction_schema == PRODUCT else []
        return FetchResult(url=url, ok=True, status_code=200, html=url, items=items)

    def generate(html, query):
        sent.append(html)
        return PRODUCT

    monkeypatch.setattr(Crawl4AIConnector, "fetch", fetch)
    monkeypatch.setattr(llm, "generate_css_schema", generate)
    allowed = f"{demo_site}/novatel.html"
    urls = {"Allowed": allowed, "Private": f"{demo_site}/private/internal-prices.html",
            "Metadata": "http://169.254.169.254/latest/meta-data/"}
    out = run_acquisition([SourceSpec(source_id=uuid4(), name=n, url=u) for n, u in urls.items()],
                          execution_id=uuid4(), project_id=uuid4(), config_version=1,
                          storage=LocalStorage(tmp_path))
    tasks = {t.source_name: t for t in out.tasks}
    assert opened == [allowed, allowed]                        # schema probe, then collection
    assert sent == [allowed]
    assert tasks["Allowed"].status == TaskStatus.SUCCEEDED     # the generated schema was used
    assert "extraction schema written by the LLM" in tasks["Allowed"].notes
    assert tasks["Private"].status == TaskStatus.SKIPPED       # robots.txt
    assert tasks["Metadata"].status == TaskStatus.SKIPPED      # SSRF


def test_llm_is_told_the_field_names(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini/test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    seen = {}
    monkeypatch.setattr(llm.JsonCssExtractionStrategy, "generate_schema", lambda **kw: seen.update(kw) or PRODUCT)
    assert llm.generate_css_schema("<html></html>", "Compare prices.") == PRODUCT
    assert set(json.loads(seen["target_json_example"])) == {"product_name", "price_raw"}
    assert seen["query"].startswith("Compare prices.") and "availability" in seen["query"]


@pytest.mark.parametrize("names, missing", [
    (["product_name", "price_raw"], []),
    (["name", "price"], []),                                   # also accepted by processing
    (["product_name", "prix"], ["price_raw"]),
    (["modele", "prix"], ["product_name", "price_raw"]),
])
def test_missing_fields(names, missing):
    assert llm.missing_fields({"fields": [{"name": n} for n in names]}) == missing
    assert llm.missing_fields({"baseFields": [{"name": n} for n in names]}) == missing


def test_wrong_llm_field_names_are_reported(demo_site, tmp_path, monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "127.0.0.1")
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0")
    monkeypatch.setenv("LLM_PROVIDER", "gemini/test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")

    async def fetch(self, url, **kwargs):
        return FetchResult(url=url, ok=True, status_code=200, html=url, items=[{"product_name": "S26", "prix": "8 999"}])

    monkeypatch.setattr(Crawl4AIConnector, "fetch", fetch)
    monkeypatch.setattr(llm, "generate_css_schema",
                        lambda html, query: {"fields": [{"name": "product_name"}, {"name": "prix"}]})
    out = run_acquisition([SourceSpec(source_id=uuid4(), name="Shop", url=f"{demo_site}/novatel.html")],
                          execution_id=uuid4(), project_id=uuid4(), config_version=1,
                          storage=LocalStorage(tmp_path))
    assert any("no price_raw field" in n for n in out.tasks[0].notes)
