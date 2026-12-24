"""Processing stage (owner: M4).

ExtractedRecord (raw, as found)  ->  ProcessedRecord (clean, comparable)  +  QualityReport
Every ProcessedRecord keeps raw_record_id, so any number can be traced back to its page.
The project's entity types decide which fields exist and how each is normalised.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from sentinelle_contracts import (AttributeSpec, EntityType, ExtractedRecord, ProcessedRecord, ProcessingOutput,
                                  QualityReport, RecordType, generic_entity_type)

from .cleaning import clean_text, normalize, parse_date
from .matching import canonical_names
from .nlp import detect_language, keywords


def _raw(fields: dict[str, Any], spec: AttributeSpec) -> Any:
    return next((fields[k] for k in (spec.key, *spec.fields) if fields.get(k) not in (None, "")), None)


def _entity(r: ExtractedRecord, et: EntityType, default_currency: str | None) -> ProcessedRecord:
    f = r.fields
    out = ProcessedRecord(raw_record_id=r.record_id, execution_id=r.execution_id, source_id=r.source_id,
                          competitor=r.competitor, record_type=RecordType.PRODUCT_OFFER, entity_type=et.key,
                          country=r.country, observed_at=r.collected_at, source_url=r.source_url)
    name, texts, used = "", [], set()
    for spec in et.attributes:
        used |= {spec.key, *spec.fields}
        raw = _raw(f, spec)
        value, metric = normalize(raw, spec, r.currency or default_currency)
        if spec.key == et.name_from:
            name = clean_text(raw)
            continue
        if spec.type == "text":
            texts.append(raw)
            continue
        if value is not None and value != "unknown":
            out.attributes[spec.key] = value
        if metric and spec.metric:
            out.metrics[spec.key] = metric
        if spec.type == "money" and metric and out.price is None:       # the first money attribute is THE price
            out.price, out.currency = metric.value, metric.currency
            del out.attributes[spec.key]
        if spec.vocabulary == "availability":
            out.availability = value
            out.attributes.pop(spec.key, None)
    for key in et.variant_on:                    # the variant is often written in the name only
        spec = next(a for a in et.attributes if a.key == key)
        if key not in out.attributes and spec.type == "quantity" and (v := normalize(name, spec)[0]):
            out.attributes[key] = v
    out.variant = " / ".join(str(out.attributes[k]) for k in et.variant_on if out.attributes.get(k)) or None
    out.attributes.update({k: v for k, v in f.items() if k not in used and v not in (None, "")})
    out.entity, out.clean_text = name or None, clean_text(name, *texts)
    return out


def _article(r: ExtractedRecord) -> ProcessedRecord:
    f = r.fields
    title = clean_text(f.get("title") or f.get("name"))
    skip = ("title", "name", "summary", "description", "text")
    return ProcessedRecord(raw_record_id=r.record_id, execution_id=r.execution_id, source_id=r.source_id,
                           competitor=r.competitor, record_type=r.record_type, entity=title or None, country=r.country,
                           observed_at=parse_date(f.get("published") or f.get("date")) or r.collected_at,
                           clean_text=clean_text(title, *(f.get(k) for k in skip[2:])), source_url=r.source_url,
                           attributes={k: v for k, v in f.items() if k not in skip and v not in (None, "")})


def process_records(raw: list[ExtractedRecord], default_currency: str | None = None,
                    entity_types: list[EntityType] | None = None,
                    known: Mapping[str, list[str]] | None = None,
                    aliases: Mapping[str, Mapping[str, str]] | None = None) -> ProcessingOutput:
    """`known`: names of the entities the project already has, per entity type.
    `aliases`: names that a person said mean another one."""
    types = {t.key: t for t in entity_types or [generic_entity_type()]}
    first = next(iter(types.values()))
    out = [_entity(r, types.get(r.entity_type or "", first), default_currency)
           if r.record_type == RecordType.PRODUCT_OFFER else _article(r) for r in raw]

    for key, et in types.items():
        rows = [p for p in out if p.entity_type == key and p.entity]
        units = {u: v for a in et.attributes if a.key in et.variant_on for u, v in a.units.items()}
        names = canonical_names([p.entity for p in rows if p.entity], ignore_words=et.ignore_words, units=units,
                                threshold=et.match_threshold, known=(known or {}).get(key, []))
        for p in rows:
            p.entity = names.get(p.entity or "", p.entity)
            p.entity = (aliases or {}).get(key, {}).get(p.entity or "", p.entity)
        # A missing variant is filled in only when the entity has exactly one everywhere else.
        variants: dict[str, set[str]] = defaultdict(set)
        for p in rows:
            if p.variant:
                variants[p.entity or ""].add(p.variant)
        for p in rows:
            if p.variant is None and len(variants[p.entity or ""]) == 1:
                p.variant = next(iter(variants[p.entity or ""]))
    for p in out:
        p.language, p.keywords = detect_language(p.clean_text), keywords(p.clean_text)

    # deduplicate: same competitor + entity + variant + price in the same country = same offer
    seen: set[tuple[Any, ...]] = set()
    for p in out:
        identity = (p.competitor, p.entity_type, p.entity, p.variant, p.price, p.currency, p.country, p.record_type, p.observed_at.date())
        p.is_duplicate = identity in seen
        seen.add(identity)
    kept = [p for p in out if not p.is_duplicate]
    offers = [p for p in kept if p.record_type == RecordType.PRODUCT_OFFER]
    has_price = {k for k, t in types.items() if any(a.type == "money" for a in t.attributes)}
    has_stock = {k for k, t in types.items() if any(a.vocabulary == "availability" for a in t.attributes)}

    def share(attr: str, rows: list[ProcessedRecord]) -> float:
        ok = sum(1 for p in rows if getattr(p, attr) not in (None, "", "unknown"))
        return round(ok / len(rows), 3) if rows else 1.0

    priced = [p for p in offers if p.entity_type in has_price]
    completeness = {"entity": share("entity", kept), "price": share("price", priced),
                    "availability": share("availability", [p for p in offers if p.entity_type in has_stock]),
                    "language": share("language", kept)}
    warnings = []
    if missing := [p for p in priced if p.price is None]:
        warnings.append(f"{len(missing)} offer(s) without a usable price (e.g. {missing[0].competitor}: {missing[0].entity})")
    for et in types.values():
        for spec in et.attributes:
            if not spec.required or spec.key == et.name_from or spec.type in ("money", "text"):
                continue
            n = sum(1 for p in offers if p.entity_type == et.key and spec.key not in p.attributes)
            if n:
                warnings.append(f"{n} record(s) without the required field '{spec.key}'")
    currencies = {p.currency for p in kept if p.currency}
    if len(currencies) > 1:
        warnings.append(f"several currencies found ({', '.join(sorted(currencies))}): compared only where a dated "
                        "exchange rate exists")
    return ProcessingOutput(records=kept, quality=QualityReport(
        raw_records=len(raw), processed_records=len(kept), duplicates_removed=len(out) - len(kept),
        completeness=completeness, warnings=warnings))
