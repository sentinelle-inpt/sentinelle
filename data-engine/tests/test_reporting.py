"""M6 — reporting tests: CSV and PDF exports."""
from uuid import uuid4

from sentinelle_contracts import AnalysisSettings, AnalysisType
from data_engine.analytics import run_analyses
from data_engine.processing import process_records
from data_engine.reporting import render_csv, render_pdf

ALL = AnalysisSettings(modules=list(AnalysisType))


def test_reports(raw_records, tmp_path):
    out = process_records(raw_records)
    res = run_analyses(out.records, ALL, execution_id=uuid4(), config_version=1)
    assert render_csv(out.records).decode("utf-8-sig").startswith("competitor,entity,price")
    data, fmt = render_pdf(project={"name": "Demo", "objective": "Test"},
                           execution={"id": "x", "config_version": 1, "status": "completed"},
                           results=res, quality=out.quality, tasks=[])
    assert fmt in ("pdf", "html") and len(data) > 1000
    if fmt == "pdf":
        assert data[:4] == b"%PDF"
    html = data.decode("utf-8", "ignore") if fmt == "html" else ""
    assert fmt == "pdf" or "SWOT per competitor" in html
