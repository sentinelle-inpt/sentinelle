"""Exchange rates: import, official download, and the table given to the analyses."""
from __future__ import annotations

from collections.abc import Iterable

import httpx
from defusedxml import ElementTree
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_engine.common.fx import FxTable
from sentinelle_contracts import FxRate as Rate

from .models import FxRate

ECB_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
ECB = "European Central Bank reference rate"


def store_rates(db: Session, rates: Iterable[Rate]) -> int:
    """Insert, or replace the rate of the same day and pair."""
    existing = {(r.day, r.base, r.quote): r for r in db.scalars(select(FxRate))}
    n = 0
    for r in rates:
        row = existing.get((r.day, r.base, r.quote))
        if row:
            row.rate, row.source = r.rate, r.source
        else:
            row = FxRate(**r.model_dump())
            existing[r.day, r.base, r.quote] = row
            db.add(row)
        n += 1
    db.flush()
    return n


def fx_table(db: Session, max_age_days: int) -> FxTable:
    return FxTable([Rate(day=r.day, base=r.base, quote=r.quote, rate=r.rate, source=r.source)
                    for r in db.scalars(select(FxRate))], max_age_days)


def parse_ecb(xml: bytes) -> list[Rate]:
    root = ElementTree.fromstring(xml)
    return [Rate(day=day.attrib["time"], base="EUR", quote=c.attrib["currency"], rate=float(c.attrib["rate"]), source=ECB)
            for day in root.iter() if "time" in day.attrib for c in day if "currency" in c.attrib]


def download_ecb() -> list[Rate]:
    """About 30 currencies against the euro, last 90 days. The Moroccan dirham is not published there."""
    r = httpx.get(ECB_URL, timeout=30, trust_env=False)
    r.raise_for_status()
    return parse_ecb(r.content)
