"""Competitor comparison (owner: M5) — the required MVP analysis.

For every product sold by at least two competitors: each competitor's price, the cheapest,
the price gap. Per competitor: offers, cheapest positions, average price index
(100 = cheapest on the market for that product).
"""
from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from ..common.fx import FxTable
from sentinelle_contracts import (AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord,
                                  RecordType)

METHOD_VERSION = "2.1"        # 2.1: equal lowest prices have no single cheapest seller. 2.0: same variant only; amounts converted at the rate of the day they were seen


def _ev(p: ProcessedRecord) -> Evidence:
    return Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url)


def offer_labels(offers: list[ProcessedRecord]) -> dict[UUID, str]:
    """Name shown for each offer. The variant is added only when the entity has several."""
    variants: dict[str | None, set[str | None]] = defaultdict(set)
    for p in offers:
        variants[p.entity].add(p.variant)
    return {p.processed_id: f"{p.entity} · {p.variant or 'variant not stated'}" if len(variants[p.entity]) > 1
            else str(p.entity) for p in offers}


def compare_competitors(records: list[ProcessedRecord], *, execution_id: UUID, config_version: int,
                        currency: str | None = None, fx: FxTable | None = None) -> AnalysisResult:
    offers = [p for p in records if p.record_type == RecordType.PRODUCT_OFFER and p.entity and p.competitor]
    competitors = sorted({p.competitor for p in offers})
    labels = offer_labels(offers)
    fx = fx or FxTable()
    known = {p.currency for p in offers if p.currency}
    target = currency if currency and known - {currency} else None      # nothing to convert: keep published prices
    conversions: dict[UUID, dict] = {}
    amounts: dict[UUID, float] = {}
    for p in offers:
        if p.price is None:
            continue
        amounts[p.processed_id] = p.price
        if target and p.currency and p.currency != target:
            c = fx.convert(p.price, p.currency, target, p.observed_at.date())
            if c is None:
                continue                                                 # stays in its own currency
            amounts[p.processed_id] = round(c.amount, 2)
            conversions[p.processed_id] = {
                "competitor": p.competitor, "amount": p.price, "currency": p.currency, "to": target,
                "rate": round(c.rate, 6), "rate_date": c.rate_date.isoformat(), "source": c.source}

    def unit(p: ProcessedRecord) -> str | None:
        return target if p.processed_id in conversions else p.currency

    def price(p: ProcessedRecord) -> float | None:
        return amounts.get(p.processed_id)

    by_entity: dict[str, dict[str, ProcessedRecord]] = defaultdict(dict)
    for p in offers:
        rivals = by_entity[labels[p.processed_id]]
        cur = rivals.get(p.competitor)
        if cur is None or (price(p) is not None and (price(cur) is None or price(p) < price(cur))):
            rivals[p.competitor] = p

    table, findings = [], []
    mixed: list[str] = []
    index_sum: dict[str, list[float]] = defaultdict(list)
    cheapest_count: dict[str, int] = defaultdict(int)
    compared = same_price = 0
    for entity in sorted(by_entity):
        row = {"entity": entity}
        priced = {c: p for c, p in by_entity[entity].items() if price(p) is not None}
        for c in competitors:
            p = by_entity[entity].get(c)
            row[c] = price(p) if p else None
            row[f"{c}__availability"] = p.availability if p else None
        # An unknown currency is accepted next to ONE known currency; two known ones are never compared.
        currencies = {unit(p) for p in priced.values() if unit(p)}
        row["currencies"] = sorted(currencies)
        row["conversions"] = [conversions[p.processed_id] for p in priced.values() if p.processed_id in conversions]
        if len(currencies) > 1:
            mixed.append(entity)
        if len(priced) >= 2 and len(currencies) <= 1:
            compared += 1
            lo, hi = min(price(p) for p in priced.values()), max(price(p) for p in priced.values())
            lowest = sorted(c for c, p in priced.items() if price(p) == lo)
            alone = lowest[0] if len(lowest) == 1 else None             # a shared lowest price has no winner
            row.update(cheapest=alone, lowest=lowest, min_price=lo, max_price=hi, gap_pct=round((hi - lo) / lo * 100, 1))
            if alone:
                cheapest_count[alone] += 1
            same_price += lo == hi
            for c, p in priced.items():
                index_sum[c].append(price(p) / lo * 100)
        else:
            row.update(cheapest=None, lowest=[], min_price=None, max_price=None, gap_pct=None)
        table.append(row)

    profile = []
    for c in competitors:
        idx = index_sum.get(c)
        profile.append({"competitor": c, "offers": sum(1 for e in by_entity.values() if c in e),
                        "cheapest_on": cheapest_count.get(c, 0),
                        "avg_price_index": round(sum(idx) / len(idx), 1) if idx else None})

    if same_price:
        findings.append(Finding(
            title=f"Same price everywhere on {same_price} of {compared} comparable products",
            detail="No seller is cheaper on these products.",
            confidence="high" if compared >= 3 else "medium",
            evidence=[_ev(p) for r in table if r["lowest"] and r["min_price"] == r["max_price"]
                      for p in by_entity[r["entity"]].values() if price(p) is not None]))
    if cheapest_count:
        leader = max(profile, key=lambda r: (r["cheapest_on"], -(r["avg_price_index"] or 999)))
        ev = [_ev(by_entity[r["entity"]][leader["competitor"]]) for r in table
              if r.get("cheapest") == leader["competitor"]]
        findings.append(Finding(
            title=f"{leader['competitor']} is the cheapest on {leader['cheapest_on']} of {compared} comparable products",
            detail=f"Average price index {leader['avg_price_index']} (100 = lowest price on the market).",
            confidence="high" if compared >= 3 else "medium", evidence=ev))
    if same_price < compared:
        widest = max((r for r in table if r.get("gap_pct") is not None), key=lambda r: r["gap_pct"])
        findings.append(Finding(
            title=f"Largest price gap: {widest['entity']} ({widest['gap_pct']}%)",
            detail=f"From {widest['min_price']:g} to {widest['max_price']:g} across competitors.",
            confidence="medium",
            evidence=[_ev(p) for p in by_entity[widest["entity"]].values() if p.price is not None]))

    limitations = [
        "Only products sold by at least two competitors are compared.",
        "Prices are compared as published, without delivery costs or promotions.",
        "The result covers the configured sources only, not the whole market.",
    ]
    if mixed:
        limitations.append(f"{len(mixed)} product(s) not compared because their prices are in different "
                           f"currencies and no recent exchange rate is available: {', '.join(mixed[:5])}.")
    limitations += sorted({f"Converted at 1 {c['currency']} = {c['rate']:g} {c['to']} ({c['rate_date']}, source: {c['source']})."
                           for c in conversions.values()})
    unpriced = [p for p in offers if p.price is None]
    if unpriced:
        limitations.append(f"{len(unpriced)} offer(s) had no usable price and were left out of the comparison.")

    return AnalysisResult(
        analysis_type=AnalysisType.COMPETITOR_COMPARISON, execution_id=execution_id,
        config_version=config_version, method_version=METHOD_VERSION,
        summary=(f"{len(competitors)} competitors, {len(by_entity)} products, "
                 f"{compared} compared across at least two competitors."),
        table=table, secondary_table=profile, findings=findings, limitations=limitations)
