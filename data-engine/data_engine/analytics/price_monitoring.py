"""Price monitoring (owner: M5) — optional MVP module (DQ-08).

Compares this execution's prices with the previous execution of the same project.
First execution = baseline only (stated as such, never invented).
"""
from __future__ import annotations

from uuid import UUID

from sentinelle_contracts import (AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord,
                                  RecordType)

from .competitor_comparison import offer_labels


def _key(p: ProcessedRecord):
    return (p.competitor, p.entity, p.variant, p.country)


def monitor_prices(current: list[ProcessedRecord], previous: list[ProcessedRecord] | None, *,
                   execution_id: UUID, config_version: int) -> AnalysisResult:
    cur = {_key(p): p for p in current if p.record_type == RecordType.PRODUCT_OFFER and p.price is not None}
    if not previous:
        return AnalysisResult(
            analysis_type=AnalysisType.PRICE_MONITORING, execution_id=execution_id,
            config_version=config_version,
            summary=f"Baseline recorded: {len(cur)} priced offers. Changes appear from the next execution.",
            limitations=["No previous execution to compare with."])
    prev = {_key(p): p for p in previous if p.record_type == RecordType.PRODUCT_OFFER and p.price is not None}
    labels = offer_labels(list(cur.values()))
    table, findings = [], []
    for k, p in sorted(cur.items(), key=lambda kv: str(kv[0])):
        old = prev.get(k)
        if old is None:
            change, pct = "new", None
        elif old.currency and p.currency and old.currency != p.currency:
            change, pct = "currency_changed", None
        elif abs(p.price - old.price) < 0.005:
            change, pct = "unchanged", 0.0
        else:
            pct = round((p.price - old.price) / old.price * 100, 1)
            change = "down" if pct < 0 else "up"
        table.append({"competitor": p.competitor, "entity": labels[p.processed_id], "previous": old.price if old else None,
                      "current": p.price, "change": change, "change_pct": pct})
        if change in ("down", "up"):
            findings.append(Finding(
                title=f"{p.competitor} {'cut' if change == 'down' else 'raised'} {labels[p.processed_id]} by {abs(pct)}%",
                detail=f"{old.price:g} → {p.price:g}", confidence="high",
                evidence=[Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url)]))
    gone = [k for k in prev if k not in cur]
    moved = sum(1 for r in table if r["change"] in ("up", "down"))
    return AnalysisResult(
        analysis_type=AnalysisType.PRICE_MONITORING, execution_id=execution_id, config_version=config_version,
        summary=f"{moved} price change(s), {sum(r['change'] == 'new' for r in table)} new offer(s), {len(gone)} offer(s) no longer listed.",
        table=table, findings=findings,
        limitations=["Compares with the previous execution only; it is not a full price history."])
