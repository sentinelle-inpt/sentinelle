"""Reporting stage (owner: P5): evidence-backed PDF and CSV exports.

render_pdf() uses Jinja2 + WeasyPrint. If WeasyPrint's system libraries are missing
(common on Windows outside Docker) it returns the same report as HTML instead of failing.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from sentinelle_contracts import AnalysisResult, ProcessedRecord, QualityReport, TaskOutcome

_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html", "j2"]))


def render_csv(records: list[ProcessedRecord]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["competitor", "entity", "price", "currency", "availability", "storage",
                "source_url", "raw_record_id", "processed_id"])
    for p in records:
        w.writerow([p.competitor, p.entity, p.price, p.currency, p.availability,
                    p.attributes.get("storage"), p.source_url, p.raw_record_id, p.processed_id])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")      # BOM: Excel opens accents correctly


def render_html(*, project: dict[str, Any], execution: dict[str, Any], results: list[AnalysisResult],
                quality: QualityReport | None, tasks: list[TaskOutcome]) -> str:
    comp = next((r for r in results if r.analysis_type.value == "competitor_comparison"), None)
    rows = comp.table if comp else []
    profile = comp.secondary_table if comp else []
    competitors = [p["competitor"] for p in profile]
    return _env.get_template("report.html.j2").render(
        project=project, execution=execution, results=results, comp=comp, rows=rows,
        profile=profile, competitors=competitors, quality=quality, tasks=tasks,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))


def render_pdf(**ctx) -> tuple[bytes, str]:
    """Return (bytes, format) where format is 'pdf', or 'html' if WeasyPrint is unavailable."""
    html = render_html(**ctx)
    try:
        from weasyprint import HTML
        return HTML(string=html).write_pdf(), "pdf"
    except Exception:
        return html.encode("utf-8"), "html"


__all__ = ["render_csv", "render_html", "render_pdf"]
