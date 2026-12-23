"""Processing stage (owner: M4).

ExtractedRecord (raw, as found)  ->  ProcessedRecord (clean, comparable)  +  QualityReport
Every ProcessedRecord keeps raw_record_id, so any number can be traced back to its page.
"""
from __future__ import annotations

from sentinelle_contracts import (ExtractedRecord, ProcessedRecord, ProcessingOutput, QualityReport,
                                  RecordType)

from .cleaning import (clean_text, detect_currency, normalize_availability, normalize_storage,
                       parse_price)
from .matching import canonical_names
from .nlp import detect_language, keywords

NAME_FIELDS = ("product_name", "name", "title")
PRICE_FIELDS = ("price_raw", "price")
AVAIL_FIELDS = ("availability", "stock")
TEXT_FIELDS = ("description", "summary", "text")


def _first(fields: dict, keys: tuple[str, ...]):
    for k in keys:
        if fields.get(k) not in (None, ""):
            return fields[k]
    return None


def process_records(raw: list[ExtractedRecord], default_currency: str | None = None) -> ProcessingOutput:
    names = [str(_first(r.fields, NAME_FIELDS) or "") for r in raw]
    canon = canonical_names([n for n in names if n])

    out: list[ProcessedRecord] = []
    for r, name in zip(raw, names, strict=True):
        f = r.fields
        price_raw = _first(f, PRICE_FIELDS)
        body = clean_text(name, _first(f, TEXT_FIELDS))
        is_product = r.record_type == RecordType.PRODUCT_OFFER
        extra = {k: v for k, v in f.items()
                 if k not in NAME_FIELDS + PRICE_FIELDS + AVAIL_FIELDS + TEXT_FIELDS}
        storage = normalize_storage(f.get("storage") or name)
        if storage:
            extra["storage"] = storage
        out.append(ProcessedRecord(
            raw_record_id=r.record_id, execution_id=r.execution_id, source_id=r.source_id,
            competitor=r.competitor, record_type=r.record_type,
            entity=canon.get(name, name or None),
            price=parse_price(price_raw) if is_product else None,
            currency=detect_currency(price_raw, default_currency) if price_raw else None,
            availability=normalize_availability(_first(f, AVAIL_FIELDS)) if is_product else None,
            clean_text=body, language=detect_language(body), keywords=keywords(body),
            attributes=extra, source_url=r.source_url,
        ))

    # deduplicate: same competitor + entity + storage + price = same offer
    seen: set[tuple] = set()
    dupes = 0
    for p in out:
        key = (p.competitor, p.entity, p.attributes.get("storage"), p.price, p.record_type)
        if key in seen:
            p.is_duplicate = True
            dupes += 1
        seen.add(key)
    kept = [p for p in out if not p.is_duplicate]

    def share(attr: str) -> float:
        rows = [p for p in kept if p.record_type == RecordType.PRODUCT_OFFER] if attr in ("price", "availability") else kept
        if not rows:
            return 1.0
        ok = sum(1 for p in rows if getattr(p, attr) not in (None, "", "unknown"))
        return round(ok / len(rows), 3)

    completeness = {a: share(a) for a in ("entity", "price", "availability", "language")}
    warnings = []
    missing_price = [p for p in kept if p.record_type == RecordType.PRODUCT_OFFER and p.price is None]
    if missing_price:
        warnings.append(f"{len(missing_price)} offer(s) without a usable price "
                        f"(e.g. {missing_price[0].competitor}: {missing_price[0].entity})")
    currencies = {p.currency for p in kept if p.currency}
    if len(currencies) > 1:
        warnings.append(f"several currencies found ({', '.join(sorted(currencies))}): prices are not converted")

    quality = QualityReport(raw_records=len(raw), processed_records=len(kept),
                            duplicates_removed=dupes, completeness=completeness, warnings=warnings)
    return ProcessingOutput(records=kept, quality=quality)
