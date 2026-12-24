"""Past prices of one offer. An offer = competitor + entity + variant + country + currency: never compared across them."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from statistics import median
from typing import Optional

from sentinelle_contracts import Evidence, ProcessedRecord, RecordType

Key = tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]]


@dataclass(frozen=True)
class Point:
    competitor: Optional[str]
    entity: str
    variant: Optional[str]
    country: Optional[str]
    currency: Optional[str]
    observed_at: datetime
    value: float

    @property
    def key(self) -> Key:
        return self.competitor, self.entity, self.variant, self.country, self.currency


def priced(records: list[ProcessedRecord]) -> list[ProcessedRecord]:
    return [p for p in records if p.record_type == RecordType.PRODUCT_OFFER and p.entity and p.price is not None]


def key_of(p: ProcessedRecord) -> Key:
    return p.competitor, p.entity, p.variant, p.country, p.currency


def name_of(key: Key) -> str:
    return " · ".join(x for x in (key[1], key[2], key[3]) if x)


def evidence(p: ProcessedRecord) -> Evidence:
    return Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url)


def daily(points: list[Point]) -> dict[Key, list[tuple[date, float]]]:
    """One value per offer and day (the median), oldest first: several runs on one day count once."""
    days: dict[Key, dict[date, list[float]]] = defaultdict(lambda: defaultdict(list))
    for p in points:
        days[p.key][p.observed_at.date()].append(p.value)
    return {k: [(d, median(v)) for d, v in sorted(by_day.items())] for k, by_day in days.items()}


def latest_only(records: list[ProcessedRecord]) -> tuple[list[ProcessedRecord], list[Point]]:
    """What is true now, and what was true before. Several sources seen on the last day are all kept."""
    last: dict[Key, date] = {}
    for p in records:
        if p.record_type == RecordType.PRODUCT_OFFER and p.entity:
            last[key_of(p)] = max(p.observed_at.date(), last.get(key_of(p), date.min))
    now, before = [], []
    for p in records:
        if key_of(p) in last and p.record_type == RecordType.PRODUCT_OFFER and p.observed_at.date() < last[key_of(p)]:
            if p.price is not None:
                before.append(Point(p.competitor, str(p.entity), p.variant, p.country, p.currency, p.observed_at, p.price))
        else:
            now.append(p)
    return now, before
