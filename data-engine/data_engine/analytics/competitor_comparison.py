"""Competitor comparison (owner: M5) — the required MVP analysis.

For every product sold by at least two competitors: each competitor's price, the cheapest,
the price gap. Per competitor: offers, cheapest positions, average price index
(100 = cheapest on the market for that product).
"""
from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from sentinelle_contracts import (AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord,
                                  RecordType)

METHOD_VERSION = "1.1"        # 1.1: never compares amounts in different currencies


def _ev(p: ProcessedRecord) -> Evidence:
    return Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url)


def compare_competitors(records: list[ProcessedRecord], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    offers = [p for p in records if p.record_type == RecordType.PRODUCT_OFFER and p.entity and p.competitor]
    competitors = sorted({p.competitor for p in offers})
    by_entity: dict[str, dict[str, ProcessedRecord]] = defaultdict(dict)
    for p in offers:
        cur = by_entity[p.entity].get(p.competitor)
        if cur is None or (p.price is not None and (cur.price is None or p.price < cur.price)):
            by_entity[p.entity][p.competitor] = p

    table, findings = [], []
    mixed: list[str] = []
    index_sum: dict[str, list[float]] = defaultdict(list)
    cheapest_count: dict[str, int] = defaultdict(int)
    compared = 0
    for entity in sorted(by_entity):
        row = {"entity": entity}
        priced = {c: p for c, p in by_entity[entity].items() if p.price is not None}
        for c in competitors:
            p = by_entity[entity].get(c)
            row[c] = p.price if p and p.price is not None else None
            row[f"{c}__availability"] = p.availability if p else None
        # An unknown currency is accepted next to ONE known currency; two known ones are never compared.
        currencies = {p.currency for p in priced.values() if p.currency}
        row["currencies"] = sorted(currencies)
        if len(currencies) > 1:
            mixed.append(entity)
        if len(priced) >= 2 and len(currencies) <= 1:
            compared += 1
            lo_c = min(priced, key=lambda c: priced[c].price)
            lo, hi = priced[lo_c].price, max(p.price for p in priced.values())
            row.update(cheapest=lo_c, min_price=lo, max_price=hi, gap_pct=round((hi - lo) / lo * 100, 1))
            cheapest_count[lo_c] += 1
            for c, p in priced.items():
                index_sum[c].append(p.price / lo * 100)
        else:
            row.update(cheapest=None, min_price=None, max_price=None, gap_pct=None)
        table.append(row)

    profile = []
    for c in competitors:
        idx = index_sum.get(c)
        profile.append({"competitor": c, "offers": sum(1 for e in by_entity.values() if c in e),
                        "cheapest_on": cheapest_count.get(c, 0),
                        "avg_price_index": round(sum(idx) / len(idx), 1) if idx else None})

    if compared:
        leader = max(profile, key=lambda r: (r["cheapest_on"], -(r["avg_price_index"] or 999)))
        ev = [_ev(by_entity[r["entity"]][leader["competitor"]]) for r in table
              if r.get("cheapest") == leader["competitor"]]
        findings.append(Finding(
            title=f"{leader['competitor']} is the cheapest on {leader['cheapest_on']} of {compared} comparable products",
            detail=f"Average price index {leader['avg_price_index']} (100 = lowest price on the market).",
            confidence="high" if compared >= 3 else "medium", evidence=ev))
        widest = max((r for r in table if r.get("gap_pct") is not None), key=lambda r: r["gap_pct"])
        findings.append(Finding(
            title=f"Largest price gap: {widest['entity']} ({widest['gap_pct']}%)",
            detail=f"From {widest['min_price']:.0f} to {widest['max_price']:.0f} across competitors.",
            confidence="medium",
            evidence=[_ev(p) for p in by_entity[widest["entity"]].values() if p.price is not None]))

    limitations = [
        "Only products sold by at least two competitors are compared.",
        "Prices are compared as published, without delivery costs or promotions.",
        "The result covers the configured sources only, not the whole market.",
    ]
    if mixed:
        limitations.append(f"{len(mixed)} product(s) not compared because their prices are in different "
                           f"currencies: {', '.join(mixed[:5])}.")
    unpriced = [p for p in offers if p.price is None]
    if unpriced:
        limitations.append(f"{len(unpriced)} offer(s) had no usable price and were left out of the comparison.")

    return AnalysisResult(
        analysis_type=AnalysisType.COMPETITOR_COMPARISON, execution_id=execution_id,
        config_version=config_version, method_version=METHOD_VERSION,
        summary=(f"{len(competitors)} competitors, {len(by_entity)} products, "
                 f"{compared} compared across at least two competitors."),
        table=table, secondary_table=profile, findings=findings, limitations=limitations)
