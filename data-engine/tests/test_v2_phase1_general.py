"""Phase 1: any market, from configuration only."""
import re
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

import data_engine
from data_engine.analytics import in_scope, run_analyses
from data_engine.common.fx import FxTable
from data_engine.processing import process_records
from data_engine.processing.matching import canonical_names
from sentinelle_contracts import (AnalysisSettings, AttributeSpec, CollectionSettings, DateRange, EntityType,
                                  ExtractedRecord, FxRate, RecordType, load_template, load_templates)

EX, PJ = uuid4(), uuid4()


def rec(comp, fields, **kw):
    return ExtractedRecord(execution_id=EX, project_id=PJ, config_version=1, source_id=uuid4(), source_url=f"https://{comp}.test",
                           competitor=comp, raw_storage_key="k", fields=fields, **kw)


def compare(raw, types, currency="MAD", fx=None):
    out = process_records(raw, entity_types=types)
    return out, run_analyses(out.records, AnalysisSettings(currency=currency), execution_id=EX, config_version=1, fx=fx)[0]


def test_no_market_vocabulary_in_the_code():
    words = {w for t in load_templates().values() for e in t.config.entity_types for w in e.ignore_words}
    words |= {"smartphone", "iphone", "galaxy", "laptop", "mad", "eur", "usd", "dirham"} - {"plan"}
    words -= {"plan", "offre", "formule"}
    root = Path(data_engine.__file__).parent
    for folder in ("processing", "analytics", "common"):
        for path in (root / folder).glob("*.py"):
            code = re.sub(r'""".*?"""|#.*', "", path.read_text(encoding="utf-8"), flags=re.S).lower()
            found = {w for w in words if re.search(rf"\b{re.escape(w)}\b", code)}
            assert not found, f"{path.name} names a market: {found}"


def test_variants_are_not_compared_together():
    phones = load_template("retail-smartphones-demo").config.entity_types
    _, comp = compare([rec("A", {"product_name": "Galaxy S26 128 Go", "price_raw": "9000 MAD"}),
                       rec("B", {"product_name": "Samsung Galaxy S26 512 Go", "price_raw": "12000 MAD"}),
                       rec("C", {"product_name": "Galaxy S26", "storage": "512 Go", "price_raw": "11000 MAD"})], phones)
    rows = {r["entity"]: r for r in comp.table}
    assert rows["Samsung Galaxy S26 · 512 GB"]["cheapest"] == "C"
    assert rows["Samsung Galaxy S26 · 128 GB"]["gap_pct"] is None


def test_another_market_needs_configuration_only():
    loans = load_template("banking-offers").config.entity_types
    out = process_records([rec("Bank", {"title": "Crédit auto", "rate": "4,5 %", "duration": "60 mois", "fee": "250 EUR"},
                               country="FR")], entity_types=loans)
    p = out.records[0]
    assert (p.entity, p.price, p.currency, p.country) == ("Crédit auto", 250.0, "EUR", "FR")
    assert p.metrics["interest_rate"].value == 4.5 and p.metrics["duration"].unit == "months"
    assert set(p.attributes) == {"interest_rate", "duration"}


RATES = FxTable([FxRate(day=date(2026, 12, 21), base="EUR", quote="MAD", rate=10.8, source="Test bank"),
                 FxRate(day=date(2026, 12, 21), base="EUR", quote="USD", rate=1.2, source="Test bank")])
DAY = datetime(2026, 12, 23, tzinfo=timezone.utc)


def test_conversion_states_rate_date_and_source():
    generic = [EntityType(attributes=[AttributeSpec(key="name"), AttributeSpec(key="price", type="money", metric=True)])]
    raw = [rec("FR", {"name": "Desk", "price": "100 €"}, collected_at=DAY), rec("MA", {"name": "Desk", "price": "1 000 MAD"}, collected_at=DAY)]
    _, comp = compare(raw, generic, fx=RATES)
    row = comp.table[0]
    assert (row["FR"], row["MA"], row["cheapest"]) == (1080.0, 1000.0, "MA")
    assert row["conversions"][0] == {"competitor": "FR", "amount": 100.0, "currency": "EUR", "to": "MAD", "rate": 10.8,
                                     "rate_date": "2026-12-21", "source": "Test bank"}
    assert any("1 EUR = 10.8 MAD (2026-12-21, source: Test bank)" in x for x in comp.limitations)
    _, without = compare(raw, generic)
    assert without.table[0]["cheapest"] is None and any("no recent exchange rate" in x for x in without.limitations)


def test_rate_lookup():
    assert RATES.convert(12, "USD", "MAD", date(2026, 12, 23)).amount == pytest.approx(108)     # through EUR
    assert RATES.convert(1, "EUR", "MAD", date(2026, 12, 20)) is None                            # never a future rate
    assert RATES.convert(1, "EUR", "MAD", date(2027, 2, 1)) is None                              # too old


def test_scope_filters_countries_dates_and_news():
    raw = [rec("A", {"name": "x"}, country="MA", collected_at=DAY), rec("B", {"name": "x"}, country="FR", collected_at=DAY),
           rec("N", {"title": "Prices fall in the market", "published": "Mon, 21 Dec 2026 09:00:00 GMT"}, record_type=RecordType.NEWS_ARTICLE),
           rec("N", {"title": "Old story about the market", "published": "2026-01-05"}, record_type=RecordType.NEWS_ARTICLE)]
    records = process_records(raw).records
    def names(**kw):
        return [p.clean_text[:3] + (p.competitor or "") for p in in_scope(records, CollectionSettings(**kw), DAY.date())]
    assert names(countries=["ma"]) == ["xA", "PriN", "OldN"]
    assert names(date_range=DateRange(last_days=30)) == ["xA", "xB", "PriN"]
    assert names(news_must_match=True, keywords=["fall"]) == ["xA", "xB", "PriN"]


def test_names_stay_stable_and_numbers_matter():
    assert canonical_names(["Super Desk"], known=["Super Desk Deluxe", "super desk"])["Super Desk"] == "super desk"
    m = canonical_names(["Wireless Headphones Studio 14", "Wireless Headphones Studio 15"], threshold=90)
    assert len(set(m.values())) == 2


@pytest.mark.parametrize("bad", [
    lambda: EntityType(attributes=[AttributeSpec(key="price")]),
    lambda: EntityType(attributes=[AttributeSpec(key="name"), AttributeSpec(key="name")]),
    lambda: DateRange(start=date(2026, 2, 1), end=date(2026, 1, 1)),
    lambda: CollectionSettings(countries=["Morocco"]), lambda: CollectionSettings(timezone="Mars/Base"),
])
def test_wrong_configuration_is_refused(bad):
    with pytest.raises(ValidationError):
        bad()


def test_every_template_is_complete():
    for t in load_templates().values():
        assert {"en", "fr", "ar"} <= set(t.name) and {"en", "fr", "ar"} <= set(t.description), t.key
        assert t.demo == any("{demo_site}" in s.url for s in t.sources)
