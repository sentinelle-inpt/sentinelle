"""P5 — analytics and reporting tests."""
from uuid import uuid4

from sentinelle_contracts import AnalysisSettings, AnalysisType
from data_engine.analytics import run_analyses
from data_engine.processing import process_records
from data_engine.reporting import render_csv, render_pdf


def test_competitor_comparison(raw_records):
    processed = process_records(raw_records, default_currency="MAD").records
    res = run_analyses(processed, AnalysisSettings(), execution_id=uuid4(), config_version=1)
    comp = res[0]
    assert comp.analysis_type == AnalysisType.COMPETITOR_COMPARISON
    s26 = next(r for r in comp.table if r["entity"] == "Samsung Galaxy S26")
    assert s26["cheapest"] == "AtlasMobile" and s26["gap_pct"] == 2.3
    assert comp.findings and comp.findings[0].evidence            # every finding has evidence
    assert {p["competitor"] for p in comp.secondary_table} == {"NovaTel", "AtlasMobile", "SoukPhone"}


def test_price_monitoring_baseline_then_change(raw_records):
    settings = AnalysisSettings(modules=[AnalysisType.COMPETITOR_COMPARISON, AnalysisType.PRICE_MONITORING])
    first = process_records(raw_records).records
    base = run_analyses(first, settings, execution_id=uuid4(), config_version=1)[1]
    assert "Baseline" in base.summary
    raw_records[3].fields["price_raw"] = "8 499"                  # AtlasMobile cuts the S26
    second = process_records(raw_records).records
    mon = run_analyses(second, settings, execution_id=uuid4(), config_version=1, previous=first)[1]
    assert any(r["change"] == "down" and r["competitor"] == "AtlasMobile" for r in mon.table)


def test_reports(raw_records, tmp_path):
    out = process_records(raw_records)
    res = run_analyses(out.records, AnalysisSettings(), execution_id=uuid4(), config_version=1)
    assert render_csv(out.records).decode("utf-8-sig").startswith("competitor,entity,price")
    data, fmt = render_pdf(project={"name": "Demo", "objective": "Test"},
                           execution={"id": "x", "config_version": 1, "status": "completed"},
                           results=res, quality=out.quality, tasks=[])
    assert fmt in ("pdf", "html") and len(data) > 1000
    if fmt == "pdf":
        assert data[:4] == b"%PDF"
