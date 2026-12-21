"""Shared fixtures: a local copy of the three fictional competitor sites (no Internet needed)."""
import functools
import http.server
import socket
import threading
from pathlib import Path
from uuid import uuid4

import pytest

from sentinelle_contracts import ExtractedRecord, RecordType

SITE = Path(__file__).resolve().parents[2] / "infrastructure" / "demo-sites"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def demo_site():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    port = _free_port()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()


@pytest.fixture
def raw_records():
    ex, pj, s1, s2, s3 = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()

    def rec(src, comp, name, price, stock):
        return ExtractedRecord(execution_id=ex, project_id=pj, config_version=1, source_id=src,
                               source_url=f"https://{comp.lower()}.test/", competitor=comp,
                               record_type=RecordType.PRODUCT_OFFER, raw_storage_key="k",
                               fields={"product_name": name, "price_raw": price, "availability": stock})
    s4 = uuid4()

    def news(title, summary):
        return ExtractedRecord(execution_id=ex, project_id=pj, config_version=1, source_id=s4,
                               source_url="https://news.test/", record_type=RecordType.NEWS_ARTICLE,
                               raw_storage_key="k", fields={"title": title, "summary": summary})
    return [
        rec(s1, "NovaTel", "Galaxy S26 128 Go", "8 999 MAD", "En stock"),
        rec(s1, "NovaTel", "iPhone 17 256 Go", "13 490 MAD", "En stock"),
        rec(s1, "NovaTel", "iPhone 17 256 Go", "13 490 MAD", "En stock"),          # exact duplicate
        rec(s2, "AtlasMobile", "Samsung Galaxy S26 (128 Go)", "8 799", "Disponible"),
        rec(s2, "AtlasMobile", "Apple iPhone 17 (256 Go)", "13 290", "Disponible"),
        rec(s2, "AtlasMobile", "Apple iPhone 17 Pro (256 Go)", "16 990", "Disponible"),
        rec(s3, "SoukPhone", "Galaxy S26", "8 950 DH", "Oui"),
        rec(s3, "SoukPhone", "iPhone 17", "", "Prix sur demande"),
        news("AtlasMobile cuts Galaxy S26 price", "Holiday promotion on the Galaxy S26 at AtlasMobile."),
        news("NovaTel opens a new store", "NovaTel expands with same-day delivery."),
        news("iPhone 17 demand stays strong", "AtlasMobile and SoukPhone extend delivery times."),
    ]
