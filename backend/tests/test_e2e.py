"""M6 (integration) — the acceptance demonstration, end to end:
create project -> add sources -> launch -> background tasks -> records with provenance
-> competitor comparison -> report download. Needs a headless browser (Playwright)."""
import pytest

from app.seed import demo_sources
from sentinelle_contracts import load_template


@pytest.mark.browser
def test_end_to_end(client, login, demo_site):
    h = login("e2e@test.ma")
    p = client.post("/api/projects", headers=h, json={
        "name": "Smartphones demo", "config": {
            "objective": "Compare smartphone prices",
            **load_template("retail-smartphones-demo").config.model_dump(mode="json", exclude={"objective"})}}).json()
    for s in demo_sources(demo_site):
        assert client.post(f"/api/projects/{p['id']}/sources", json=s, headers=h).status_code == 201

    ex = client.post(f"/api/projects/{p['id']}/executions", headers=h)
    assert ex.status_code == 202                                   # R-10: answered at once
    detail = client.get(f"/api/executions/{ex.json()['id']}", headers=h).json()
    assert detail["status"] == "partially_completed", detail["log"]  # robots.txt source skipped
    acq = {t["source_name"]: t["status"] for t in detail["tasks"] if t["task_type"] == "acquisition"}
    assert acq["AtlasMobile (JavaScript site)"] == "succeeded"
    assert acq["NovaTel internal page (robots.txt test)"] == "skipped"
    assert acq["SoukPhone"] == "partial"                           # one missing price, flagged

    eid = detail["id"]
    raw = client.get(f"/api/executions/{eid}/records?limit=100", headers=h).json()
    assert raw["total"] == 4 + 4 + 3 + 8 and all(r["raw_storage_key"] for r in raw["items"])   # 3 shops + 8 news
    results = client.get(f"/api/executions/{eid}/results", headers=h).json()
    comp = next(r for r in results if r["analysis_type"] == "competitor_comparison")["payload"]
    s26 = next(r for r in comp["table"] if r["entity"] == "Samsung Galaxy S26")
    assert s26["cheapest"] == "AtlasMobile"
    types = {r["analysis_type"] for r in results}
    assert types == {"competitor_comparison", "price_monitoring", "swot", "trend_detection"}
    trends = next(r for r in results if r["analysis_type"] == "trend_detection")["payload"]
    assert trends["secondary_table"][0]["competitor"] == "AtlasMobile"          # leads the share of voice

    reports = client.get(f"/api/executions/{eid}/reports", headers=h).json()
    assert {r["format"] for r in reports} >= {"csv"}
    pdf = next(r for r in reports if r["format"] in ("pdf", "html"))
    dl = client.get(f"/api/executions/{eid}/reports/{pdf['id']}/download", headers=h)
    assert dl.status_code == 200 and len(dl.content) > 1000

    # second run: price monitoring now compares with the first one
    ex2 = client.post(f"/api/projects/{p['id']}/executions", headers=h).json()
    res2 = client.get(f"/api/executions/{ex2['id']}/results", headers=h).json()
    mon = next(r for r in res2 if r["analysis_type"] == "price_monitoring")["payload"]
    assert "Baseline" not in mon["summary"]
