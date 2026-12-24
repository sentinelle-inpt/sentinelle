"""Phase 0: one group of regression tests per problem listed in docs/architecture-v2.md, section 2."""
import asyncio
import http.server
import threading
from uuid import uuid4

import pytest

from data_engine.acquisition import run_acquisition
from data_engine.acquisition.connectors.api_connector import ApiConnector
from data_engine.analytics import run_analyses
from data_engine.common.storage import LocalStorage
from data_engine.processing import process_records
from data_engine.processing.cleaning import normalize_availability, parse_price
from sentinelle_contracts import AnalysisSettings, ExtractedRecord, SourceSpec, SourceType, TaskStatus


class Site:
    """A throwaway local web server. `routes`: path -> (status, headers, body)."""

    def __init__(self, routes):
        self.hits, outer = [], self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.hits.append((self.path, dict(self.headers)))
                status, headers, body = routes.get(self.path.split("?")[0], (404, {}, b""))
                self.send_response(status)
                for k, v in {"Content-Type": "text/html", **headers}.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def paths(self):
        return [p for p, _ in self.hits]


@pytest.fixture
def site():
    made = []

    def make(routes):
        made.append(Site(routes))
        return made[-1]
    yield make
    for s in made:
        s.srv.shutdown()


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("SSRF_ALLOW_HOSTS", "127.0.0.1")
    monkeypatch.setenv("RATE_LIMIT_SECONDS", "0")


def collect(tmp_path, url, kind=SourceType.RSS_FEED, schema=None):
    spec = SourceSpec(source_id=uuid4(), name="s", url=url, source_type=kind, extraction_schema=schema)
    return run_acquisition([spec], execution_id=uuid4(), project_id=uuid4(), config_version=1,
                           storage=LocalStorage(tmp_path))


CARD = {"baseSelector": "div.c", "fields": [{"name": "t", "selector": "p", "type": "text"}]}
PAGE = b"<html><body><h1>Shop</h1>" + b"<div class=c><p>Some product name</p></div>" * 5 + b"</body></html>"
API = {"official_api": True, "fields": {"a": "a"}}


# ---------------------------------------------------------------- problem 1: server secrets
@pytest.mark.parametrize("where", ["params", "headers"])
def test_api_source_cannot_read_server_secrets(site, tmp_path, monkeypatch, where):
    monkeypatch.setenv("JWT_SECRET", "top-secret-value")
    s = site({"/api": (200, {}, b"[]")})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/api", SourceType.API, {**API, where: {"x": "${JWT_SECRET}"}})
    assert "top-secret-value" not in str(s.hits)
    assert out.tasks[0].status == TaskStatus.FAILED
    assert "top-secret-value" not in out.model_dump_json()


def test_source_key_is_bound_to_its_host(monkeypatch):
    monkeypatch.setenv("SOURCE_KEY_X", "api.example.com|k-123")
    r = asyncio.run(ApiConnector().fetch("https://evil.example.net/", extraction_schema={"params": {"k": "${SOURCE_KEY_X}"}}))
    assert not r.ok and "may not be sent to evil.example.net" in r.error
    r = asyncio.run(ApiConnector().fetch("http://api.example.com/", extraction_schema={"params": {"k": "${SOURCE_KEY_X}"}}))
    assert not r.ok and "https" in r.error


# ---------------------------------------------------------------- problem 2: SSRF through the browser
@pytest.mark.browser
def test_browser_redirect_cannot_reach_a_refused_address(site, tmp_path):
    internal = site({"/secret": (200, {}, PAGE)})
    s = site({"/": (302, {"Location": f"http://localhost:{internal.port}/secret"}, b"")})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/", SourceType.STATIC_PAGE, CARD)
    assert internal.hits == []                       # not even contacted, by either browser connector
    assert out.records == [] and out.tasks[0].status == TaskStatus.SKIPPED      # refused by the safety rules
    assert any("BLOCKED connection to localhost" in line for line in out.log)


@pytest.mark.browser
def test_page_scripts_cannot_reach_a_refused_address(site, tmp_path):
    internal = site({"/i": (200, {"Access-Control-Allow-Origin": "*"}, b"x")})
    html = PAGE + f"<img src='http://localhost:{internal.port}/i'><script>fetch('http://localhost:{internal.port}/i')</script>".encode()
    s = site({"/": (200, {}, html)})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/", SourceType.STATIC_PAGE, CARD)
    assert len(out.records) == 1 and internal.hits == []     # the page itself still works


def test_http_redirect_cannot_reach_a_refused_address(site, tmp_path):
    internal = site({"/f": (200, {}, b"<rss><channel><item><title>x</title></item></channel></rss>")})
    s = site({"/feed": (302, {"Location": f"http://localhost:{internal.port}/f"}, b"")})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/feed")
    assert internal.hits == [] and out.records == []


# ---------------------------------------------------------------- problem 3: currencies
def offers(*rows):
    e = uuid4()
    return [ExtractedRecord(execution_id=e, project_id=uuid4(), config_version=1, source_id=uuid4(),
                            source_url="https://x.test", competitor=c, raw_storage_key="k",
                            fields={"product_name": "Phone X", "price_raw": p}) for c, p in rows]


def test_different_currencies_are_never_compared():
    recs = process_records(offers(("A", "900 EUR"), ("B", "5000 MAD")), "MAD").records
    comp = run_analyses(recs, AnalysisSettings(), execution_id=uuid4(), config_version=1)[0]
    assert comp.table[0]["cheapest"] is None and comp.table[0]["gap_pct"] is None
    assert any("different currencies" in x for x in comp.limitations)


# ---------------------------------------------------------------- problem 5: misread values
@pytest.mark.parametrize("raw,expected", [
    ("Non disponible", "out_of_stock"), ("unavailable", "out_of_stock"), ("Not available", "out_of_stock"),
    ("Produit plus disponible", "out_of_stock"), ("Currently not in stock", "out_of_stock"),
    ("غير متوفر", "out_of_stock"), ("متوفر", "in_stock"), ("Disponible", "in_stock"),
    ("Disponible sur commande", "on_order"), ("Oui", "in_stock"), ("yesterday", "unknown"),
])
def test_availability_wording(raw, expected):
    assert normalize_availability(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("1.299 MAD", 1299.0), ("12.990 DH", 12990.0), ("12.99 €", 12.99), ("0.999 €", 0.999),
    ("1.299 TND", 1.299), ("1,299 TND", 1.299), ("1,299 $", 1299.0), ("1.299.000", 1299000.0), ("1,299,000", 1299000.0),
])
def test_price_separators(raw, expected):
    assert parse_price(raw) == expected


# ---------------------------------------------------------------- problem 8: robots.txt
FEED = b"<rss version='2.0'><channel><title>t</title><item><title>hello</title></item></channel></rss>"


@pytest.mark.parametrize("robots,status", [(404, TaskStatus.SUCCEEDED), (500, TaskStatus.SKIPPED), (403, TaskStatus.SKIPPED)])
def test_unreadable_robots_means_no(site, tmp_path, robots, status):
    s = site({"/robots.txt": (robots, {}, b""), "/feed": (200, {}, FEED)})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/feed")
    assert (out.tasks[0].status in (TaskStatus.SUCCEEDED, TaskStatus.PARTIAL)) == (status == TaskStatus.SUCCEEDED)
    assert ("/feed" in s.paths()) == (status == TaskStatus.SUCCEEDED)


def test_api_sources_follow_robots_unless_declared_official(site, tmp_path):
    s = site({"/robots.txt": (200, {}, b"User-agent: *\nDisallow: /api"), "/api": (200, {}, b'[{"a":1}]')})
    url = f"http://127.0.0.1:{s.port}/api"
    assert collect(tmp_path, url, SourceType.API, {"fields": {"a": "a"}}).tasks[0].status == TaskStatus.SKIPPED
    assert collect(tmp_path, url, SourceType.API, API).tasks[0].status == TaskStatus.SUCCEEDED


def test_redirect_into_a_disallowed_path_is_discarded(site, tmp_path):
    s = site({"/robots.txt": (200, {}, b"User-agent: *\nDisallow: /private"),
              "/feed": (302, {"Location": "/private/feed"}, b""), "/private/feed": (200, {}, FEED)})
    out = collect(tmp_path, f"http://127.0.0.1:{s.port}/feed")
    assert out.tasks[0].status == TaskStatus.SKIPPED and out.records == []
