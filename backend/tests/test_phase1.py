"""Phase 1: templates run without code, versions freeze their sources, exchange rates."""
import pytest

from app import fx
from app.seed import demo_sources
from sentinelle_contracts import load_template


def make(client, h, site, key, **collection):
    config = load_template(key).config.model_dump(mode="json")
    config["collection"].update(collection)
    p = client.post("/api/projects", headers=h, json={"name": key, "config": config}).json()
    for s in demo_sources(site, key):
        assert client.post(f"/api/projects/{p['id']}/sources", json=s, headers=h).status_code == 201
    return p["id"]


def run(client, h, pid):
    ex = client.post(f"/api/projects/{pid}/executions", headers=h).json()
    detail = client.get(f"/api/executions/{ex['id']}", headers=h).json()
    results = client.get(f"/api/executions/{ex['id']}/results", headers=h).json()
    return detail, {r["analysis_type"]: r["payload"] for r in results}


@pytest.mark.browser
def test_second_market_runs_from_its_template(client, login, demo_site):
    h = login("saas@test.ma")
    csv = "day,base,quote,rate,source\n" + "".join(f"{d},EUR,MAD,10.8,Test\n{d},EUR,USD,1.2,Test\n" for d in _days())
    r = client.post("/api/fx/import", headers=h, files={"file": ("rates.csv", csv)})
    assert r.status_code == 200 and r.json()["currencies"] == ["EUR", "MAD", "USD"]
    pid = make(client, h, demo_site, "saas-pricing-demo")
    detail, results = run(client, h, pid)
    assert detail["status"] == "completed", detail["log"]
    rows = {r["entity"]: r for r in results["competitor_comparison"]["table"]}
    starter = rows["Plan Starter"]
    assert starter["Tasklane"] == pytest.approx(86.4) and starter["Boardly"] == pytest.approx(81) and starter["cheapest"] == "Mahamma"
    assert {c["source"] for c in starter["conversions"]} == {"Test", "Test, through EUR"}
    assert "Plan Business · monthly" in rows and rows["Plan Business · yearly"]["gap_pct"] is None      # periods are not mixed
    page = client.get(f"/api/executions/{detail['id']}/processed?search=Business", headers=h).json()["items"]
    assert {i["country"] for i in page} == {"FR", "US"} and page[0]["attributes"]["storage"] == "1 TB"


def _days():
    from datetime import date, timedelta
    return [date.today() - timedelta(days=n) for n in (0, 1)]


@pytest.mark.browser
def test_date_range_changes_results_and_report(client, login, demo_site):
    h = login("dates@test.ma")
    pid = make(client, h, demo_site, "retail-smartphones-demo")
    _, before = run(client, h, pid)
    assert before["trend_detection"]["summary"].startswith("8 articles")
    cfg = client.get(f"/api/projects/{pid}/config", headers=h).json()
    assert cfg["version"] == 1 and len(cfg["settings"]["sources"]) == 5      # frozen by the run
    cfg["settings"]["collection"]["date_range"] = {"start": "2026-12-18", "end": "2026-12-19"}
    assert client.put(f"/api/projects/{pid}/config", headers=h, json=cfg["settings"]).json()["version"] == 2
    detail, after = run(client, h, pid)
    assert after["trend_detection"]["summary"].startswith("2 articles")
    assert any("were left out" in line for line in detail["log"])


def test_sources_are_part_of_the_version(client, login, monkeypatch):
    monkeypatch.setattr("app.pipeline.start_execution", lambda *a: None)
    h = login("versions@test.ma")
    src = {"name": "S", "url": "http://127.0.0.1/x", "extraction_schema": {"baseSelector": "p", "fields": []}}
    pid = client.post("/api/projects", headers=h, json={"name": "Versions", "config": {"objective": "o"}}).json()["id"]
    s = client.post(f"/api/projects/{pid}/sources", headers=h, json=src).json()
    launch = lambda: client.post(f"/api/projects/{pid}/executions", headers=h).json()["config_version"]  # noqa: E731
    assert [launch(), launch()] == [1, 1]
    client.patch(f"/api/projects/{pid}/sources/{s['id']}", headers=h, json={**src, "country": "MA"})
    assert launch() == 2
    old, new = sorted(client.get(f"/api/projects/{pid}/configs", headers=h).json(), key=lambda c: c["version"])
    assert old["settings"]["sources"][0]["country"] is None and new["settings"]["sources"][0]["country"] == "MA"


def test_templates_and_rate_import_errors(client, login):
    h = login("fx@test.ma")
    templates = {t["key"]: t for t in client.get("/api/templates", headers=h).json()}
    assert len(templates) >= 6 and "{demo_site}" not in str(templates)
    r = client.post("/api/fx/import", headers=h, files={"file": ("r.csv", "day,base,quote,rate,source\n2026-12-21,EUR,Dirham,10,x\n")})
    assert r.status_code == 422 and "line 2: quote" in r.json()["detail"]["errors"][0]
    assert client.get("/api/fx/rates", headers=login("other-fx@test.ma")).json() == []


def test_ecb_format():
    xml = b"""<?xml version="1.0"?><g:Envelope xmlns:g="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
    <Cube><Cube time="2026-12-22"><Cube currency="USD" rate="1.17"/><Cube currency="GBP" rate="0.87"/></Cube></Cube></g:Envelope>"""
    rates = fx.parse_ecb(xml)
    assert [(r.quote, r.rate, str(r.day)) for r in rates] == [("USD", 1.17, "2026-12-22"), ("GBP", 0.87, "2026-12-22")]
