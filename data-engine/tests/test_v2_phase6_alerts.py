from datetime import datetime, timezone
from uuid import uuid4

import pytest

from data_engine.alerts import evaluate
from data_engine.processing.matching import uncertain_pairs
from sentinelle_contracts import AlertSpec, AnalysisResult, AnalysisType, ProcessedRecord

RUN = uuid4()


def offer(who, item, price, stock="in_stock", currency="MAD"):
    return ProcessedRecord(raw_record_id=uuid4(), execution_id=RUN, source_id=uuid4(), competitor=who, entity_type="product", entity=item, price=price,
                           currency=currency, availability=stock, observed_at=datetime(2026, 12, 20, tzinfo=timezone.utc))


BEFORE = [offer("A", "P", 100), offer("A", "Q", 100), offer("B", "P", 100)]


@pytest.mark.parametrize("spec, now, expected", [
    ({"kind": "price_change", "direction": "down"}, [offer("A", "P", 80), offer("A", "Q", 97), offer("B", "P", 120)], ["A: P -20.0% (100 → 80 MAD)"]),
    ({"kind": "price_change", "competitors": ["B"]}, [offer("A", "P", 80), offer("B", "P", 120)], ["B: P +20.0% (100 → 120 MAD)"]),
    ({"kind": "price_change"}, [offer("A", "P", 10, currency="EUR")], []),                                     # another currency is not a price cut
    ({"kind": "threshold", "value": 90}, [offer("A", "P", 80), offer("B", "P", 95)], ["A: P: price 80 MAD, below 90"]),
    ({"kind": "new_item"}, [offer("A", "New", 5), offer("C", "P", 5), *BEFORE], ["A: New is new"]),           # C was not read last time
    ({"kind": "out_of_stock"}, [offer("A", "P", 100, "out_of_stock"), offer("B", "P", 1, "unknown")], ["A: P is out of stock"])])
def test_rules(spec, now, expected):
    assert [h.text for h in evaluate(AlertSpec(**spec), now, BEFORE, [])] == expected


def test_a_threshold_is_told_once_and_a_first_run_invents_no_news():
    low = [offer("A", "P", 80)]
    assert evaluate(AlertSpec(kind="threshold", value=90), low, low, []) == []
    assert evaluate(AlertSpec(kind="new_item"), low, None, []) == evaluate(AlertSpec(kind="price_change"), low, None, []) == []


def test_news_rules_need_enough_articles():
    def result(kind, table):
        return AnalysisResult(analysis_type=kind, execution_id=RUN, config_version=1, summary="", table=table)
    trends = result(AnalysisType.TREND_DETECTION, [{"term": "A", "kind": "competitor", "current": 6, "previous": 2}, {"term": "B", "kind": "competitor", "current": 2, "previous": 0}])
    tone = result(AnalysisType.SENTIMENT, [{"competitor": "A", "articles": 5, "score": -0.6}, {"competitor": "B", "articles": 1, "score": -1}])
    assert [h.competitor for h in evaluate(AlertSpec(kind="news_spike"), [], [], [trends, tone])] == ["A"]
    assert [h.competitor for h in evaluate(AlertSpec(kind="bad_tone"), [], [], [trends, tone])] == ["A"]


def test_only_close_names_with_the_same_numbers_are_asked():
    pairs = uncertain_pairs(["Galaxy S26 Ultra Edition", "Redmi Note 15", "Table lamp"], ["Galaxy S26 Ultra Editon X", "Redmi Note 14", "Chair"])
    assert [(a, b) for a, b, _ in pairs] == [("Galaxy S26 Ultra Editon X", "Galaxy S26 Ultra Edition")]
