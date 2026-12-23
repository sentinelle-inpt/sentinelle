"""Battlecards and briefing: they only arrange what the other analyses found, evidence included. Nothing new is claimed."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sentinelle_contracts import AnalysisResult, AnalysisType, Finding

A = AnalysisType
ORDER = [A.ANOMALIES, A.PRICE_MONITORING, A.PROMOTIONS, A.PRICE_INDEX, A.COMPETITOR_COMPARISON, A.ASSORTMENT, A.SENTIMENT, A.FORECAST, A.TREND_DETECTION]
LEVEL = {"high": 0, "medium": 1, "low": 2}


def battlecards(results: list[AnalysisResult], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    by_type = {r.analysis_type: r for r in results}

    def rows(kind: AnalysisType) -> list[dict[str, Any]]:
        return by_type[kind].table if kind in by_type else []
    cards = []
    for profile in by_type[A.COMPETITOR_COMPARISON].secondary_table:
        c = profile["competitor"]
        swot = next((r for r in rows(A.SWOT) if r["competitor"] == c), {})
        cards.append({
            **profile,
            "index_by_country": {r["country"] or "": r["index"] for r in rows(A.PRICE_INDEX) if r["competitor"] == c},
            "price_moves": [{"item": r["entity"], "change_pct": r["change_pct"]} for r in rows(A.PRICE_MONITORING)
                            if r["competitor"] == c and r["change"] in ("up", "down")][:5],
            "promotions": [{"item": r["item"], "discount_pct": r["discount_pct"]} for r in rows(A.PROMOTIONS) if r["competitor"] == c][:5],
            "missing_items": [r["entity"] for r in rows(A.ASSORTMENT) if c in r["missing_at"]][:5],
            "tone": next((r["tone"] for r in rows(A.SENTIMENT) if r["competitor"] == c), None),
            "strengths": [i["text"] for i in swot.get("strengths", [])][:3], "weaknesses": [i["text"] for i in swot.get("weaknesses", [])][:3]})
    absent = [a.value for a in (A.PRICE_MONITORING, A.PROMOTIONS, A.ASSORTMENT, A.SWOT) if a not in by_type]
    return AnalysisResult(analysis_type=A.BATTLECARDS, execution_id=execution_id, config_version=config_version, summary=f"{len(cards)} battlecard(s).",
                          table=cards, limitations=[f"Not switched on, so not shown on the cards: {', '.join(absent)}."] if absent else [])


def briefing(results: list[AnalysisResult], *, execution_id: UUID, config_version: int, top: int = 7) -> AnalysisResult:
    """At most two findings per analysis, so that one noisy module cannot fill the page."""
    chosen: list[tuple[int, int, Finding]] = []
    for r in results:
        if r.analysis_type in ORDER:
            best = sorted(r.findings, key=lambda f: LEVEL.get(f.confidence, 1))[:2]
            chosen += [(LEVEL.get(f.confidence, 1), ORDER.index(r.analysis_type), f) for f in best if f.evidence]
    chosen.sort(key=lambda x: x[:2])
    findings = [f for _, _, f in chosen[:top]]
    return AnalysisResult(analysis_type=A.BRIEFING, execution_id=execution_id, config_version=config_version,
                          summary=f"{len(findings)} point(s) to know from this run." if findings else "Nothing notable in this run.", findings=findings,
                          limitations=["Chosen by confidence, then by kind of finding. Findings without a source record are left out."])
