"""Analytics stage (owner: M5). Public interface: run_analyses()."""
from __future__ import annotations

from uuid import UUID

from sentinelle_contracts import AnalysisResult, AnalysisSettings, AnalysisType, ProcessedRecord

from .competitor_comparison import compare_competitors
from .price_monitoring import monitor_prices
from .swot import build_swot
from .trends import detect_trends


def run_analyses(records: list[ProcessedRecord], settings: AnalysisSettings, *, execution_id: UUID,
                 config_version: int, previous: list[ProcessedRecord] | None = None) -> list[AnalysisResult]:
    """Run only the modules the user selected (R-16). Competitor comparison always runs: SWOT builds on it."""
    ctx = dict(execution_id=execution_id, config_version=config_version)
    comparison = compare_competitors(records, **ctx)
    results = [comparison]
    monitoring = trends = None
    if AnalysisType.PRICE_MONITORING in settings.modules:
        monitoring = monitor_prices(records, previous, **ctx)
        results.append(monitoring)
    if AnalysisType.TREND_DETECTION in settings.modules:
        trends = detect_trends(records, previous, **ctx)
        results.append(trends)
    if AnalysisType.SWOT in settings.modules:
        mentions = {r["competitor"]: r["mentions"] for r in trends.secondary_table} if trends else None
        results.append(build_swot(records, comparison, price_changes=monitoring.table if monitoring else None,
                                  mentions=mentions, **ctx))
    return results


__all__ = ["run_analyses", "compare_competitors", "monitor_prices", "build_swot", "detect_trends"]
