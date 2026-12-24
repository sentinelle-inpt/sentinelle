"""Analytics stage (owner: P5). Public interface: run_analyses()."""
from __future__ import annotations

from uuid import UUID

from sentinelle_contracts import AnalysisResult, AnalysisSettings, AnalysisType, ProcessedRecord

from .competitor_comparison import compare_competitors
from .price_monitoring import monitor_prices


def run_analyses(records: list[ProcessedRecord], settings: AnalysisSettings, *, execution_id: UUID,
                 config_version: int, previous: list[ProcessedRecord] | None = None) -> list[AnalysisResult]:
    """Run only the modules the user selected (R-16). Competitor comparison is always run."""
    results = [compare_competitors(records, execution_id=execution_id, config_version=config_version)]
    if AnalysisType.PRICE_MONITORING in settings.modules:
        results.append(monitor_prices(records, previous, execution_id=execution_id, config_version=config_version))
    return results


__all__ = ["run_analyses", "compare_competitors", "monitor_prices"]
