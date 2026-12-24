from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from data_engine.analytics import Point, run_analyses
from data_engine.analytics.over_time import forecast
from sentinelle_contracts import AnalysisSettings, AnalysisType, FxRate, Metric, ProcessedRecord
from data_engine.common.fx import FxTable

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
RUN = uuid4()


def offer(who, item, price, country="MA", currency="MAD", **kw):
    return ProcessedRecord(raw_record_id=uuid4(), execution_id=RUN, source_id=uuid4(), competitor=who, entity_type="product", entity=item, country=country,
                           price=price, currency=currency, observed_at=NOW, source_url="https://x.example/a", **kw)


def past(who, item, values, country="MA", currency="MAD"):
    return [Point(who, item, None, country, currency, NOW - timedelta(days=len(values) - i), v) for i, v in enumerate(values)]


def run(records, history=(), modules=tuple(AnalysisType), fx=None):
    out = run_analyses(records, AnalysisSettings(modules=[m for m in modules if m != AnalysisType.SENTIMENT]), execution_id=RUN, config_version=1,
                       history=list(history), fx=fx)
    return {r.analysis_type: r for r in out}


def test_price_index_is_per_country_and_converts():
    fx = FxTable([FxRate(day=NOW.date(), base="EUR", quote="MAD", rate=10, source="t")])
    r = run([offer("A", "P", 90), offer("B", "P", 110), offer("A", "P", 12, "FR", "EUR"), offer("B", "P", 8, "FR", "EUR"), offer("A", "Q", 1)], fx=fx)
    got = {(x["country"], x["competitor"]): x["index"] for x in r[AnalysisType.PRICE_INDEX].table}
    assert got == {("MA", "A"): 90, ("MA", "B"): 110, ("FR", "A"): 120, ("FR", "B"): 80}
    no_rate = run([offer("A", "P", 90), offer("B", "P", 9, currency="EUR")])[AnalysisType.PRICE_INDEX]
    assert no_rate.table == [] and "exchange rate" in no_rate.limitations[1]


def test_promotions_announced_or_observed_but_not_from_one_earlier_price():
    records = [offer("A", "P", 80, metrics={"price": Metric(value=80), "regular_price": Metric(value=100)}), offer("B", "P", 80), offer("C", "P", 80)]
    r = run(records, past("B", "P", [100, 100, 100]) + past("C", "P", [100]))[AnalysisType.PROMOTIONS]
    assert [(x["competitor"], x["kind"], x["discount_pct"]) for x in r.table] == [("A", "announced", 20), ("B", "observed", 20)]
    assert all(f.evidence for f in r.findings)


def test_gaps_ignore_items_only_one_shop_sells():
    r = run([offer("A", "P", 1), offer("B", "P", 1), offer("C", "Special", 1)])[AnalysisType.ASSORTMENT]
    assert r.table == [{"country": "MA", "entity": "P", "sold_by": ["A", "B"], "missing_at": ["C"]}]


def test_anomalies_use_the_offers_own_history():
    usual = [100, 101, 99, 100, 102, 100, 98]
    r = run([offer("A", "P", 60), offer("B", "P", 103), offer("C", "P", 60)], past("A", "P", usual) + past("B", "P", usual) + past("C", "P", [100]))
    assert [x["competitor"] for x in r[AnalysisType.ANOMALIES].table] == ["A"]
    assert "1 offer(s) not checked" in r[AnalysisType.ANOMALIES].limitations[1]


def series(values, step=1):
    return [(date(2026, 1, 1) + timedelta(days=i * step), v) for i, v in enumerate(values)]


def test_forecast_is_refused_when_history_is_short_and_shows_method_and_range():
    assert "needs 8 days" in forecast(series([1, 2, 3])) and "over 7" in forecast(series([1] * 8))
    up = forecast(series([100 + 2 * i for i in range(20)]))
    assert up["method"] == "linear trend" and up["forecast"] == pytest.approx(138 + 2 * up["days_ahead"], abs=0.1)
    noisy = forecast(series([100, 104, 97, 101, 99, 103, 98, 100, 102, 96, 101, 99, 100, 103, 98, 101]))
    assert noisy["low"] < noisy["forecast"] < noisy["high"] and noisy["days_ahead"] <= 14
    r = run([offer("A", "P", 100), offer("B", "P", 100)], past("A", "P", [100] * 20))[AnalysisType.FORECAST]
    assert len(r.table) == 1 and r.secondary_table[0]["competitor"] == "B" and "needs" in r.secondary_table[0]["reason"]


def test_forecast_range_holds_about_eight_times_out_of_ten():
    import random
    rnd, hits = random.Random(7), 0  # noqa: S311
    for _ in range(400):
        v = [1000.0]
        for _ in range(44):
            v.append(v[-1] + rnd.gauss(0, 10))
        f = forecast(series(v[:31]))
        hits += f["low"] <= v[30 + f["days_ahead"]] <= f["high"]
    assert 0.68 <= hits / 400 <= 0.92


def test_battlecards_and_briefing_add_nothing_without_evidence():
    r = run([offer("A", "P", 60), offer("B", "P", 100), offer("C", "Q", 5)], past("A", "P", [100] * 7))
    card = r[AnalysisType.BATTLECARDS].table[0]
    assert card["competitor"] == "A" and card["promotions"][0]["discount_pct"] == 40
    b = r[AnalysisType.BRIEFING]
    assert 0 < len(b.findings) <= 7 and all(f.evidence for f in b.findings)
    titles = {f.title for k, x in r.items() if k != AnalysisType.BRIEFING for f in x.findings}
    assert {f.title for f in b.findings} <= titles
    assert run([])[AnalysisType.BRIEFING].summary == "Nothing notable in this run."
