"""Compares a run with the one before it and says what a rule wants to know. Pure: no database, nothing is sent here."""
from __future__ import annotations

from sentinelle_contracts import AlertSpec, AnalysisResult, AnalysisType, Hit, ProcessedRecord, RecordType

from .analytics.history import Key, key_of, latest_only, name_of

MIN_ARTICLES, SPIKE = 3, 2.0


def _offers(records: list[ProcessedRecord]) -> dict[Key, ProcessedRecord]:
    return {key_of(p): p for p in latest_only(records)[0] if p.record_type == RecordType.PRODUCT_OFFER and p.entity}


def _value(p: ProcessedRecord | None, metric: str) -> float | None:
    if p is None:
        return None
    return p.metrics[metric].value if metric in p.metrics else p.price if metric == "price" else None


def evaluate(spec: AlertSpec, current: list[ProcessedRecord], previous: list[ProcessedRecord] | None, results: list[AnalysisResult]) -> list[Hit]:
    def wanted(competitor: str | None, entity: str | None = None) -> bool:
        return (not spec.competitors or competitor in spec.competitors) and (not spec.entities or entity in spec.entities)

    if spec.kind in ("news_spike", "bad_tone"):
        return _news(spec, results, wanted)
    now, before = _offers(current), _offers(previous or [])
    known = {p.competitor for p in before.values()}
    known_items = {(p.competitor, p.entity) for p in before.values()}
    hits: list[Hit] = []
    told: set[tuple[str | None, str | None]] = set()

    def hit(p: ProcessedRecord, text: str) -> None:
        hits.append(Hit(text=text, competitor=p.competitor, entity=p.entity, source_url=p.source_url, raw_record_id=p.raw_record_id))

    for key, p in sorted(now.items(), key=lambda x: str(x[0])):
        if not wanted(p.competitor, p.entity):
            continue
        old, name = before.get(key), f"{p.competitor or '?'}: {name_of(key)}"
        if spec.kind == "new_item":
            # A source that failed last time makes everything look new: only competitors seen last time count.
            if p.competitor in known and (p.competitor, p.entity) not in known_items | told:
                told.add((p.competitor, p.entity))
                hit(p, f"{p.competitor}: {p.entity} is new")
        elif spec.kind == "out_of_stock":
            if old and old.availability == "in_stock" and p.availability == "out_of_stock":
                hit(p, f"{name} is out of stock")
        else:
            value, last = _value(p, spec.metric), _value(old, spec.metric)
            unit = p.currency or "" if spec.metric == "price" else ""
            if value is None:
                continue
            if spec.kind == "price_change" and last:
                pct = (value - last) / abs(last) * 100
                if abs(pct) >= spec.percent and spec.direction in ("any", "down" if pct < 0 else "up"):
                    hit(p, f"{name} {pct:+.1f}% ({last:g} → {value:g} {unit})".replace(" )", ")"))
            elif spec.kind == "threshold" and spec.value is not None:
                def crossed(v: float, limit: float = spec.value) -> bool:
                    return v < limit if spec.op == "below" else v > limit
                if crossed(value) and (last is None or not crossed(last)):        # told once, when the line is crossed
                    hit(p, f"{name}: {spec.metric} {value:g} {unit}".strip() + f", {spec.op} {spec.value:g}")
    return hits


def _news(spec: AlertSpec, results: list[AnalysisResult], wanted) -> list[Hit]:  # type: ignore[no-untyped-def]
    by_type = {r.analysis_type: r for r in results}
    hits = []
    if spec.kind == "news_spike" and (r := by_type.get(AnalysisType.TREND_DETECTION)):
        for row in r.table:
            now, before = row["current"], row["previous"]
            if row["kind"] == "competitor" and wanted(row["term"]) and before is not None and now >= MIN_ARTICLES and now >= SPIKE * max(before, 1):
                hits.append(Hit(text=f"{row['term']} is in {now} articles, against {before} last time", competitor=row["term"]))
    if spec.kind == "bad_tone" and (r := by_type.get(AnalysisType.SENTIMENT)):
        limit = -0.3 if spec.value is None else spec.value
        for row in r.table:
            if wanted(row["competitor"]) and row["articles"] >= MIN_ARTICLES and row["score"] <= limit:
                hits.append(Hit(text=f"News about {row['competitor']} is negative (score {row['score']:g}, {row['articles']} articles)", competitor=row["competitor"]))
    return hits
