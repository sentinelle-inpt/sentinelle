"""One moment in the market: price level by country, promotions, assortment gaps."""
from __future__ import annotations

from collections import defaultdict
from statistics import mean, median
from typing import Any
from uuid import UUID

from sentinelle_contracts import AnalysisResult, AnalysisType, Finding, ProcessedRecord, RecordType

from ..common.fx import FxTable
from .history import Point, daily, evidence, key_of, name_of, priced

REGULAR = ("regular_price", "list_price", "old_price", "original_price")
DROP_PCT, MIN_DAYS = 10.0, 3


def index_by_country(records: list[ProcessedRecord], *, currency: str, fx: FxTable | None, execution_id: UUID, config_version: int) -> AnalysisResult:
    """100 = average of all competitors for the same item in the same country."""
    fx = fx or FxTable()
    items: dict[tuple[Any, ...], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    skipped = 0
    for p in priced(records):
        if not p.competitor or p.price is None:
            continue
        c = fx.convert(p.price, p.currency or currency, currency, p.observed_at.date())
        if c is None:
            skipped += 1
            continue
        items[p.country, p.entity, p.variant][p.competitor].append(c.amount)
    index: dict[tuple[str | None, str], list[float]] = defaultdict(list)
    for (country, _, _), rivals in items.items():
        if len(rivals) < 2:
            continue
        price = {c: min(v) for c, v in rivals.items()}
        base = mean(price.values())
        for who, v in price.items():
            index[country, who].append(v / base * 100 if base else 100)
    table: list[dict[str, Any]] = [{"country": k or None, "competitor": c, "index": round(mean(v), 1), "items": len(v)}
             for (k, c), v in sorted(index.items(), key=lambda x: (x[0][0] or "", mean(x[1])))]
    findings = []
    for country in dict.fromkeys(r["country"] for r in table):
        rows = [r for r in table if r["country"] == country]
        low, high = rows[0], rows[-1]
        if high["index"] - low["index"] >= 1:
            findings.append(Finding(
                title=f"{low['competitor']} has the lowest prices{f' in {country}' if country else ''} (index {low['index']:g})",
                detail=f"{high['competitor']} has the highest (index {high['index']:g}). 100 = average for the same items.",
                confidence="high" if low["items"] >= 5 else "medium" if low["items"] >= 2 else "low",
                evidence=[evidence(p) for p in priced(records) if p.country == country and p.competitor == low["competitor"]][:5]))
    notes = ["Only items sold by at least two competitors in the same country are counted; each item weighs the same."]
    if skipped:
        notes.append(f"{skipped} price(s) left out: no recent exchange rate to {currency}.")
    return AnalysisResult(analysis_type=AnalysisType.PRICE_INDEX, execution_id=execution_id, config_version=config_version,
                          summary=f"Price level of {len({r['competitor'] for r in table})} competitors in {len({r['country'] for r in table})} market(s).",
                          table=table, findings=findings, limitations=notes)


def find_promotions(records: list[ProcessedRecord], history: list[Point], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    past = daily(history)
    rows: list[dict[str, Any]] = []
    findings: list[tuple[float, Finding]] = []
    for p in priced(records):
        price = p.price or 0
        published = next((p.metrics[k].value for k in REGULAR if k in p.metrics), None)
        before = [v for d, v in past.get(key_of(p), []) if d < p.observed_at.date()][-60:]
        if published and published > price:
            kind, usual = "announced", published
        elif len(before) >= MIN_DAYS and price <= median(before) * (1 - DROP_PCT / 100):
            kind, usual = "observed", median(before)
        else:
            continue
        pct = round((usual - price) / usual * 100, 1)
        rows.append({"competitor": p.competitor, "item": name_of(key_of(p)), "kind": kind, "price": price, "usual_price": round(usual, 2),
                     "currency": p.currency, "discount_pct": pct})
        findings.append((pct, Finding(
            title=f"{p.competitor}: {pct:g}% off {name_of(key_of(p))}",
            detail=f"{usual:g} → {price:g} {p.currency or ''}. " + ("The page shows the old price." if kind == "announced" else
                                                                     f"Compared with its median over {len(before)} earlier days."),
            confidence="high" if kind == "announced" else "medium", evidence=[evidence(p)])))
    rows.sort(key=lambda r: -float(r["discount_pct"] or 0))
    return AnalysisResult(analysis_type=AnalysisType.PROMOTIONS, execution_id=execution_id, config_version=config_version,
                          summary=f"{len(rows)} promotion(s) found.", table=rows,
                          findings=[f for _, f in sorted(findings, key=lambda x: -x[0])[:10]],
                          limitations=[f"A discount counts when the page shows an old price, or when the price is at least {DROP_PCT:g}% below its own "
                                       f"median over {MIN_DAYS} earlier days or more. Coupons and prices shown in the basket are not seen."])


def find_gaps(records: list[ProcessedRecord], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    offers = [p for p in records if p.record_type == RecordType.PRODUCT_OFFER and p.entity and p.competitor]
    sellers: dict[tuple[str | None, str], dict[str, ProcessedRecord]] = defaultdict(dict)
    active: dict[str | None, set[str]] = defaultdict(set)
    for p in offers:
        sellers[p.country, str(p.entity)][str(p.competitor)] = p
        active[p.country].add(str(p.competitor))
    rows: list[dict[str, Any]] = []
    missing: dict[str, list[tuple[str, ProcessedRecord]]] = defaultdict(list)
    for (country, entity), who in sorted(sellers.items(), key=lambda x: (x[0][0] or "", x[0][1])):
        absent = sorted(active[country] - who.keys())
        if absent and len(who) >= 2:                       # an item only one shop sells is its speciality, not a gap
            rows.append({"country": country, "entity": entity, "sold_by": sorted(who), "missing_at": absent})
            for c in absent:
                missing[c].append((entity, next(iter(who.values()))))
    findings = [Finding(title=f"{c} does not list {len(v)} item(s) that at least two others sell",
                        detail=", ".join(e for e, _ in v[:5]) + ("…" if len(v) > 5 else ""), confidence="medium",
                        evidence=[evidence(p) for _, p in v[:5]]) for c, v in sorted(missing.items(), key=lambda x: -len(x[1]))]
    return AnalysisResult(analysis_type=AnalysisType.ASSORTMENT, execution_id=execution_id, config_version=config_version,
                          summary=f"{len(rows)} assortment gap(s) among {len(sellers)} items.", table=rows, findings=findings,
                          limitations=["Covers the collected pages only: an item missing here may be sold on another page of the same site."])
