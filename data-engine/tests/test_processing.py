"""M4 — processing tests."""
import pytest

from data_engine.processing import process_records
from data_engine.processing.cleaning import normalize_availability, parse_price
from data_engine.processing.matching import canonical_names
from sentinelle_contracts import load_template

PHONES = load_template("retail-smartphones-demo").config.entity_types


@pytest.mark.parametrize("raw,expected", [
    ("8 999 MAD", 8999.0), ("8 950 DH", 8950.0), ("£51.77", 51.77), ("$1,299.00", 1299.0),
    ("1.299,00 €", 1299.0), ("12,50", 12.5), ("Prix sur demande", None), ("", None), (None, None),
])
def test_parse_price(raw, expected):
    assert parse_price(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("En stock", "in_stock"), ("Rupture", "out_of_stock"), ("Sur commande", "on_order"),
    ("Prix sur demande", "on_request"), ("", "unknown"),
])
def test_availability(raw, expected):
    assert normalize_availability(raw) == expected


def test_matching_keeps_pro_apart():
    m = canonical_names(["iPhone 17 256 Go", "Apple iPhone 17 (256 Go)", "Apple iPhone 17 Pro (256 Go)"],
                        ignore_words=["apple"], units={"Go": "GB"})
    assert m["iPhone 17 256 Go"] == m["Apple iPhone 17 (256 Go)"] == "Apple iPhone 17"
    assert m["Apple iPhone 17 Pro (256 Go)"] == "Apple iPhone 17 Pro"


def test_process_records(raw_records, entity_types=PHONES):
    out = process_records(raw_records, default_currency="MAD", entity_types=PHONES)
    assert out.quality.duplicates_removed == 1
    s26 = [p for p in out.records if p.entity == "Samsung Galaxy S26"]
    assert {p.competitor for p in s26} == {"NovaTel", "AtlasMobile", "SoukPhone"}
    assert all(p.currency == "MAD" for p in s26)
    assert any("without a usable price" in w for w in out.quality.warnings)
    assert all(p.raw_record_id for p in out.records)          # provenance kept
