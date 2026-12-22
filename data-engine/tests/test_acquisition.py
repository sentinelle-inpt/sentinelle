"""M3 — acquisition tests. Runs the 5-agent workflow on the local fictional sites.
Needs a headless browser: `playwright install chromium` (or BROWSER_CHANNEL=chrome)."""
from uuid import uuid4

import pytest

from sentinelle_contracts import SourceSpec, SourceType, TaskStatus
from data_engine.acquisition import run_acquisition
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
