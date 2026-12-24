"""Equal lowest prices have no winner: not in the comparison, and not in the SWOT built on it."""
from uuid import uuid4

from data_engine.analytics.competitor_comparison import compare_competitors
from data_engine.analytics.swot import build_swot
from sentinelle_contracts import ProcessedRecord, RecordType


def analyse(prices):
    records = [ProcessedRecord(raw_record_id=uuid4(), execution_id=uuid4(), source_id=uuid4(), competitor=c, entity=e, price=p, currency="USD",
                               record_type=RecordType.PRODUCT_OFFER, source_url="https://shop.test/") for e, row in prices.items() for c, p in row.items()]
    ctx = {"execution_id": uuid4(), "config_version": 1}
    comp = compare_competitors(records, **ctx)
    return comp, {r["competitor"]: r for r in build_swot(records, comp, **ctx).table}


def texts(row):
    return " | ".join(x["text"] for part in ("strengths", "weaknesses", "opportunities", "threats") for x in row[part])


def test_all_prices_equal():
    comp, swot = analyse({"X": {"A": 100, "B": 100}, "Y": {"A": 50, "B": 50}})
    assert [r["cheapest"] for r in comp.table] == [None, None] and comp.table[0]["lowest"] == ["A", "B"]
    assert [p["cheapest_on"] for p in comp.secondary_table] == [0, 0]
    assert [f.title for f in comp.findings] == ["Same price everywhere on 2 of 2 comparable products"]
    for row in swot.values():
        assert not any(w in texts(row) for w in ("Cheapest", "Most expensive", "lowest price", "cheaper"))


def test_one_real_winner_among_equal_prices():
    comp, _ = analyse({"X": {"A": 100, "B": 100}, "Y": {"A": 50, "B": 40}})
    assert {p["competitor"]: p["cheapest_on"] for p in comp.secondary_table} == {"A": 0, "B": 1}
    assert "B is the cheapest on 1 of 2 comparable products" in [f.title for f in comp.findings]


def test_two_share_the_lowest_price_and_undercut_the_third():
    comp, swot = analyse({"X": {"A": 100, "B": 100, "C": 101}})
    assert comp.table[0]["cheapest"] is None and comp.table[0]["lowest"] == ["A", "B"]
    assert "Most expensive on 1" in texts(swot["C"]) and "A is cheaper on 1" in texts(swot["C"]) and "B is cheaper on 1" in texts(swot["C"])
    assert "cheaper" not in texts(swot["A"])
