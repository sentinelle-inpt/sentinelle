"""M5 — analytics tests: comparison, price monitoring, SWOT, trends."""
from uuid import uuid4

from sentinelle_contracts import AnalysisSettings, AnalysisType
from data_engine.analytics import run_analyses
from data_engine.processing import process_records
from sentinelle_contracts import load_template

PHONES = load_template("retail-smartphones-demo").config.entity_types


def test_competitor_comparison(raw_records):
    processed = process_records(raw_records, default_currency="MAD", entity_types=PHONES).records
    res = run_analyses(processed, AnalysisSettings(), execution_id=uuid4(), config_version=1)
    comp = res[0]
    assert comp.analysis_type == AnalysisType.COMPETITOR_COMPARISON
    s26 = next(r for r in comp.table if r["entity"] == "Samsung Galaxy S26")
    assert s26["cheapest"] == "AtlasMobile" and s26["gap_pct"] == 2.3
    assert comp.findings and comp.findings[0].evidence            # every finding has evidence
    assert {p["competitor"] for p in comp.secondary_table} == {"NovaTel", "AtlasMobile", "SoukPhone"}


def test_price_monitoring_baseline_then_change(raw_records):
    settings = AnalysisSettings(modules=[AnalysisType.COMPETITOR_COMPARISON, AnalysisType.PRICE_MONITORING])
    first = process_records(raw_records, entity_types=PHONES).records
    base = run_analyses(first, settings, execution_id=uuid4(), config_version=1)[1]
    assert "Baseline" in base.summary
    raw_records[3].fields["price_raw"] = "8 499"                  # AtlasMobile cuts the S26
    second = process_records(raw_records, entity_types=PHONES).records
    mon = run_analyses(second, settings, execution_id=uuid4(), config_version=1, previous=first)[1]
    assert any(r["change"] == "down" and r["competitor"] == "AtlasMobile" for r in mon.table)


ALL = AnalysisSettings(modules=[AnalysisType.COMPETITOR_COMPARISON, AnalysisType.PRICE_MONITORING,
                                AnalysisType.SWOT, AnalysisType.TREND_DETECTION])


def test_swot(raw_records):
    processed = process_records(raw_records, entity_types=PHONES).records
    res = {r.analysis_type: r for r in run_analyses(processed, ALL, execution_id=uuid4(), config_version=1)}
    swot = {row["competitor"]: row for row in res[AnalysisType.SWOT].table}
    assert any("Cheapest on" in s["text"] for s in swot["AtlasMobile"]["strengths"])
    assert any("No published price" in w["text"] for w in swot["SoukPhone"]["weaknesses"])
    assert any("AtlasMobile is cheaper" in t["text"] for t in swot["NovaTel"]["threats"])
    assert res[AnalysisType.SWOT].limitations                      # never presented as strategic truth


def test_trends_baseline_then_rising(raw_records):
    first = process_records(raw_records, entity_types=PHONES).records
    t1 = {r.analysis_type: r for r in run_analyses(first, ALL, execution_id=uuid4(), config_version=1)}[AnalysisType.TREND_DETECTION]
    assert "baseline" in t1.summary
    share = {r["competitor"]: r["mentions"] for r in t1.secondary_table}
    assert share["AtlasMobile"] == 2 and share["NovaTel"] == 1
    raw_records[-1].fields["summary"] += " NovaTel also cuts prices."   # NovaTel mentioned once more
    second = process_records(raw_records, entity_types=PHONES).records
    t2 = {r.analysis_type: r for r in run_analyses(second, ALL, execution_id=uuid4(), config_version=1,
                                                   previous=first)}[AnalysisType.TREND_DETECTION]
    nova = next(r for r in t2.table if r["term"] == "NovaTel")
    assert nova["trend"] == "rising"
