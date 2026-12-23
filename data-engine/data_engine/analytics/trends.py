"""Trend detection on news (owner: M5).

Counts, in the news articles of this execution: keywords, competitor mentions (share of voice) and
product mentions. With a previous execution, each term is marked rising, falling, new or stable.
Counts only: no sentiment, and a handful of articles is a weak signal (stated in the limitations).
"""
from __future__ import annotations

import re
from collections import Counter
from uuid import UUID

from sentinelle_contracts import (AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord,
                                  RecordType)

TOP_KEYWORDS = 12
NOISE = {"the", "and", "for", "with", "its", "their", "now", "according", "some", "several", "first",
         "until", "starting", "same", "half", "les", "des", "pour", "avec", "sur", "dans", "une"}


def _news(records: list[ProcessedRecord] | None) -> list[ProcessedRecord]:
    return [p for p in records or [] if p.record_type == RecordType.NEWS_ARTICLE]


def _mentions(articles: list[ProcessedRecord], names: list[str], ignore: frozenset[str] = frozenset()) -> dict[str, list[ProcessedRecord]]:
    out: dict[str, list[ProcessedRecord]] = {n: [] for n in names}
    for a in articles:
        text = a.clean_text.lower()
        for n in names:
            short = " ".join(w for w in n.lower().split() if w not in ignore)     # the name without its brand also counts
            if any(x and re.search(rf"(?<!\w){re.escape(x)}(?!\w)", text) for x in (n.lower(), short)):
                out[n].append(a)
    return out


def _keywords(articles: list[ProcessedRecord], exclude: set[str]) -> Counter:
    """Topic words; words that belong to competitor or product names are counted separately."""
    c: Counter = Counter()
    for a in articles:
        c.update({k for k in a.keywords if k not in NOISE and k not in exclude and not k.isdigit()})
    return c


def _trend(cur: int, prev: int | None) -> str:
    if prev is None:
        return "baseline"
    if prev == 0:
        return "new" if cur else "stable"
    if cur > prev:
        return "rising"
    return "falling" if cur < prev else "stable"


def detect_trends(records: list[ProcessedRecord], previous: list[ProcessedRecord] | None, *,
                  execution_id: UUID, config_version: int, ignore_words: list[str] | None = None) -> AnalysisResult:
    ignore = frozenset(w.lower() for w in ignore_words or [])
    articles = _news(records)
    prev_articles = _news(previous) if previous else None
    competitors = sorted({p.competitor for p in records if p.competitor and p.record_type == RecordType.PRODUCT_OFFER})
    products = sorted({p.entity for p in records if p.entity and p.record_type == RecordType.PRODUCT_OFFER})

    if not articles:
        return AnalysisResult(analysis_type=AnalysisType.TREND_DETECTION, execution_id=execution_id,
                              config_version=config_version,
                              summary="No news articles in this execution: add an RSS source to detect trends.",
                              limitations=["Trend detection needs at least one news feed among the sources."])

    comp_now, prod_now = _mentions(articles, competitors), _mentions(articles, products, ignore)
    comp_prev = _mentions(prev_articles, competitors) if prev_articles is not None else None
    prod_prev = _mentions(prev_articles, products, ignore) if prev_articles is not None else None
    name_words = {w for n in competitors + products for w in re.findall(r"[a-z0-9]+", n.lower())}
    kw_now = _keywords(articles, name_words)
    kw_prev = _keywords(prev_articles, name_words) if prev_articles is not None else None

    table = []
    for kind, now, prev in (("competitor", comp_now, comp_prev), ("product", prod_now, prod_prev)):
        for name, arts in sorted(now.items(), key=lambda kv: -len(kv[1])):
            if not arts and not (prev and prev.get(name)):
                continue
            p = len(prev[name]) if prev is not None else None
            table.append({"term": name, "kind": kind, "current": len(arts), "previous": p, "trend": _trend(len(arts), p)})
    for term, n in kw_now.most_common(TOP_KEYWORDS):
        p = kw_prev.get(term, 0) if kw_prev is not None else None
        table.append({"term": term, "kind": "keyword", "current": n, "previous": p, "trend": _trend(n, p)})

    total = sum(len(v) for v in comp_now.values())
    share = [{"competitor": c, "mentions": len(v), "share_pct": round(len(v) / total * 100, 1) if total else 0.0}
             for c, v in sorted(comp_now.items(), key=lambda kv: -len(kv[1]))]

    findings = []
    if total:
        lead = share[0]
        findings.append(Finding(
            title=f"{lead['competitor']} leads the news share of voice ({lead['share_pct']}%)",
            detail=f"Mentioned in {lead['mentions']} of {len(articles)} articles.", confidence="low",
            evidence=[Evidence(processed_id=a.processed_id, raw_record_id=a.raw_record_id, source_url=a.source_url)
                      for a in comp_now[lead["competitor"]][:4]]))
    top_product = max(prod_now.items(), key=lambda kv: len(kv[1]), default=(None, []))
    if top_product[0] and top_product[1]:
        findings.append(Finding(
            title=f"Most discussed product: {top_product[0]} ({len(top_product[1])} article{'s' if len(top_product[1]) > 1 else ''})",
            detail="Counted in titles and summaries of the collected articles.", confidence="low",
            evidence=[Evidence(processed_id=a.processed_id, raw_record_id=a.raw_record_id, source_url=a.source_url)
                      for a in top_product[1][:4]]))
    rising = [r for r in table if r["trend"] in ("rising", "new")]
    if rising:
        findings.append(Finding(title=f"Rising topics since the last run: {', '.join(r['term'] for r in rising[:5])}",
                                detail="Compared with the previous execution's articles.", confidence="low"))

    return AnalysisResult(
        analysis_type=AnalysisType.TREND_DETECTION, execution_id=execution_id, config_version=config_version,
        summary=(f"{len(articles)} articles analysed"
                 + ("; first execution, so this is the baseline for trends." if prev_articles is None
                    else f"; compared with {len(prev_articles)} articles from the previous execution.")),
        table=table, secondary_table=share, findings=findings,
        limitations=["Counts mentions only: no sentiment analysis.",
                     f"Based on {len(articles)} articles from the configured feeds: a weak signal, not market research."])
