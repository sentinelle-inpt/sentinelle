"""Basic SWOT per competitor (owner: M5).

Derived ONLY from collected data: prices, catalogue, stock, recent price moves and news mentions.
It is a starting point for an analyst, not a strategic assessment; every item cites its evidence.
"""
from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from sentinelle_contracts import (AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord,
                                  RecordType)

from .competitor_comparison import offer_labels


def _ev(p: ProcessedRecord) -> dict:
    return {"processed_id": str(p.processed_id), "raw_record_id": str(p.raw_record_id), "source_url": p.source_url}


def build_swot(records: list[ProcessedRecord], comparison: AnalysisResult, *, execution_id: UUID,
               config_version: int, price_changes: list[dict] | None = None,
               mentions: dict[str, int] | None = None, near_cheapest_pct: float = 2.0) -> AnalysisResult:
    offers = [p for p in records if p.record_type == RecordType.PRODUCT_OFFER and p.competitor and p.entity]
    labels = offer_labels(offers)
    by_comp: dict[str, list[ProcessedRecord]] = defaultdict(list)
    for p in offers:
        by_comp[p.competitor].append(p)
    competitors = sorted(by_comp)
    all_entities = set(labels.values())
    rows = [r for r in comparison.table if r.get("gap_pct") is not None]
    profile = {p["competitor"]: p for p in comparison.secondary_table}
    max_offers = max((len({labels[p.processed_id] for p in v}) for v in by_comp.values()), default=0)
    mentions = mentions or {}
    top_mentioned = max(mentions, key=mentions.get) if mentions and max(mentions.values()) > 0 else None

    table, findings = [], []
    for c in competitors:
        mine = {labels[p.processed_id]: p for p in by_comp[c]}
        s, w, o, t = [], [], [], []

        cheapest = [r["entity"] for r in rows if r.get("cheapest") == c]
        dearest = [r["entity"] for r in rows if r.get(c) is not None and r[c] == r["max_price"] > r["min_price"]]
        if cheapest:
            s.append({"text": f"Cheapest on {len(cheapest)} product(s): {', '.join(cheapest)}",
                      "evidence": [_ev(mine[e]) for e in cheapest if e in mine]})
        if len(mine) == max_offers and len(competitors) > 1:
            s.append({"text": f"Widest catalogue among competitors ({len(mine)} products)", "evidence": []})
        in_stock = [p for p in mine.values() if p.availability == "in_stock"]
        if mine and len(in_stock) == len(mine):
            s.append({"text": "Every listed product is in stock", "evidence": [_ev(p) for p in in_stock][:4]})
        if top_mentioned == c:
            s.append({"text": f"Most mentioned retailer in the news ({mentions[c]} article(s))", "evidence": []})

        if dearest:
            w.append({"text": f"Most expensive on {len(dearest)} product(s): {', '.join(dearest)}",
                      "evidence": [_ev(mine[e]) for e in dearest if e in mine]})
        unavailable = [p for p in mine.values() if p.availability in ("out_of_stock", "on_request", "on_order")]
        if unavailable:
            w.append({"text": "Not immediately available: " + ", ".join(f"{p.entity} ({p.availability.replace('_', ' ')})"
                                                                          for p in unavailable),
                      "evidence": [_ev(p) for p in unavailable]})
        unpriced = [p for p in mine.values() if p.price is None]
        if unpriced:
            w.append({"text": f"No published price for {', '.join(p.entity for p in unpriced)}",
                      "evidence": [_ev(p) for p in unpriced]})

        gaps = sorted(all_entities - set(mine))
        if gaps:
            o.append({"text": f"Products sold by competitors but not listed here: {', '.join(gaps)}", "evidence": []})
        close = [r for r in rows if r.get(c) is not None and r.get("min_price") and r[c] > r["min_price"]
                 and (r[c] - r["min_price"]) / r["min_price"] * 100 <= near_cheapest_pct]
        if close:
            o.append({"text": f"Within {near_cheapest_pct:g}% of the lowest price on " + ", ".join(
                f"{r['entity']} (−{r[c] - r['min_price']:.0f} to match)" for r in close),
                      "evidence": [_ev(mine[r["entity"]]) for r in close if r["entity"] in mine]})

        undercut_by: dict[str, int] = defaultdict(int)
        for r in rows:
            if r.get(c) is not None and r[c] > r["min_price"]:
                for rival in r["lowest"]:
                    undercut_by[rival] += 1
        for rival, n in sorted(undercut_by.items(), key=lambda kv: -kv[1]):
            t.append({"text": f"{rival} is cheaper on {n} of the products both sell", "evidence": []})
        for ch in price_changes or []:
            if ch.get("competitor") != c and ch.get("change") == "down" and ch.get("entity") in mine:
                t.append({"text": f"{ch['competitor']} cut {ch['entity']} by {abs(ch['change_pct'])}% since the last run",
                          "evidence": []})

        table.append({"competitor": c, "strengths": s, "weaknesses": w, "opportunities": o, "threats": t,
                      "price_index": profile.get(c, {}).get("avg_price_index")})
        findings.append(Finding(
            title=f"{c}: {len(s)} strength(s), {len(w)} weakness(es), {len(o)} opportunity(ies), {len(t)} threat(s)",
            detail=(s[0]["text"] if s else "No clear strength in the collected data") + "; "
                   + (t[0]["text"] if t else "no direct price threat"),
            confidence="medium",
            evidence=[Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url)
                      for p in list(mine.values())[:3]]))

    return AnalysisResult(
        analysis_type=AnalysisType.SWOT, execution_id=execution_id, config_version=config_version,
        summary=f"Data-derived SWOT for {len(competitors)} competitors, from prices, catalogue, stock and news.",
        table=table, findings=findings,
        limitations=["Derived only from the collected prices, catalogue, stock and news: not a strategic assessment.",
                     "An analyst should review and complete it before any decision.",
                     "Opportunities and threats about prices assume list prices without promotions or delivery costs."])
