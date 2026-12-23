"""Analytics stage (owner: M5). Public interface: run_analyses()."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from sentinelle_contracts import (AnalysisResult, AnalysisSettings, AnalysisType, CollectionSettings, ProcessedRecord,
                                  RecordType)

from ..common.fx import FxTable
from .competitor_comparison import compare_competitors
from .history import Point, latest_only
from .market import find_gaps, find_promotions, index_by_country
from .over_time import find_anomalies, forecast_prices
from .price_monitoring import monitor_prices
from .summary import battlecards, briefing
from .swot import build_swot
from .trends import detect_trends


def in_scope(records: list[ProcessedRecord], scope: CollectionSettings, today: date) -> list[ProcessedRecord]:
    """Apply the project's countries, date range, languages and keywords."""
    words = [w.lower() for w in scope.keywords + scope.topics]

    def keep(p: ProcessedRecord) -> bool:
        if scope.countries and p.country and p.country not in scope.countries:
            return False
        if not scope.date_range.contains(p.observed_at, today):
            return False
        if p.record_type == RecordType.PRODUCT_OFFER:
            return True
        if scope.languages and p.language and p.language not in scope.languages:
            return False
        return not (scope.news_must_match and words) or any(w in p.clean_text.lower() for w in words)
    return [p for p in records if keep(p)]


def run_analyses(records: list[ProcessedRecord], settings: AnalysisSettings, *, execution_id: UUID,
                 config_version: int, previous: list[ProcessedRecord] | None = None, fx: FxTable | None = None,
                 ignore_words: list[str] | None = None, history: list[Point] | None = None,
                 extra: list[AnalysisResult] | None = None) -> list[AnalysisResult]:
    """Run only the modules the user selected (R-16). Competitor comparison always runs: SWOT builds on it.
    `extra`: results made elsewhere (sentiment needs a model), so that the summaries can use them."""
    ids = {"execution_id": execution_id, "config_version": config_version}
    chosen = settings.modules
    records, older = latest_only(records)                  # an import can bring months of dated prices at once
    previous = latest_only(previous)[0] if previous else previous
    history = [*(history or []), *older]
    comparison = compare_competitors(records, execution_id=execution_id, config_version=config_version,
                                     currency=settings.currency, fx=fx)
    results = [comparison]
    monitoring = trends = None
    if AnalysisType.PRICE_MONITORING in settings.modules:
        monitoring = monitor_prices(records, previous, execution_id=execution_id, config_version=config_version)
        results.append(monitoring)
    if AnalysisType.TREND_DETECTION in settings.modules:
        trends = detect_trends(records, previous, execution_id=execution_id, config_version=config_version,
                               ignore_words=ignore_words)
        results.append(trends)
    if AnalysisType.SWOT in settings.modules:
        mentions = {r["competitor"]: r["mentions"] for r in trends.secondary_table} if trends else None
        results.append(build_swot(records, comparison, execution_id=execution_id, config_version=config_version,
                                  price_changes=monitoring.table if monitoring else None, mentions=mentions,
                                  near_cheapest_pct=settings.near_cheapest_pct))
    if AnalysisType.PRICE_INDEX in chosen:
        results.append(index_by_country(records, currency=settings.currency, fx=fx, **ids))
    if AnalysisType.PROMOTIONS in chosen:
        results.append(find_promotions(records, history, **ids))
    if AnalysisType.ASSORTMENT in chosen:
        results.append(find_gaps(records, **ids))
    if AnalysisType.ANOMALIES in chosen:
        results.append(find_anomalies(records, history, **ids))
    if AnalysisType.FORECAST in chosen:
        results.append(forecast_prices(records, history, **ids))
    results += extra or []
    if AnalysisType.BATTLECARDS in chosen:
        results.append(battlecards(results, **ids))
    if AnalysisType.BRIEFING in chosen:
        results.append(briefing(results, **ids))
    return results


__all__ = ["Point", "run_analyses", "in_scope", "compare_competitors", "monitor_prices", "build_swot", "detect_trends"]
