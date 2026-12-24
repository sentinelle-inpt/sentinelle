from uuid import uuid4

import pytest

from sentinelle_agents import AGENTS, Toolbox, run_agent
from sentinelle_agents.designer import translate
from sentinelle_agents.sentiment import read_tone
from sentinelle_contracts import ProcessedRecord, RecordType
from sentinelle_llm import Gateway, LLMSettings
from sentinelle_llm.fake import FakeProvider

CATALOGUE = {"metrics": {"price": "Price, money"}, "values": {"competitor": ["A", "B"], "country": ["MA"], "entity": [], "variant": []}}


def llm(answers):
    fake = FakeProvider(answers)
    return Gateway(LLMSettings(_env_file=None, default="fake/m"), providers={"fake": fake}), fake


def query(**over):
    return {"metric": "price", "aggregation": "avg", "by": ["competitor"], "filters": [], "last_days": None, **over}


HOSTILE = [query(metric="price; DROP TABLE users"), query(metric="password_hash"), query(by=["day", "week"]), query(last_days=-5),
           query(filters=[{"field": "competitor", "values": ["A' OR '1'='1"], "exclude": False}])]


def test_designer_keeps_what_is_valid_and_reports_the_rest():
    bad = [{**q, "title": f"bad{i}", "type": "bar"} for i, q in enumerate(HOSTILE)] + [{**query(), "title": "no time", "type": "line"}]
    gateway, _ = llm({"DashboardDraft": {"title": "T", "widgets": [{**query(), "title": "ok", "type": "bar"}, *bad]}})
    out = run_agent(AGENTS["designer"], {"request": "prices"}, Toolbox(AGENTS["designer"], {"catalogue": lambda: CATALOGUE}, gateway, lambda *a: None, 1.0))
    assert out.status == "done" and [w["title"] for w in out.state["spec"]["widgets"]] == ["ok"] and len(out.state["dropped"]) == 6


@pytest.mark.parametrize("bad", HOSTILE)
def test_a_question_never_becomes_an_unknown_name(bad):
    gateway, _ = llm({"QuestionDraft": {"possible": True, "why_not": "", "title": "t", "type": "bar", "query": bad}})
    widget, why = translate(gateway, "x' ; DROP TABLE users --", CATALOGUE, "en")
    assert widget is None and why


def test_tone_counts_only_with_words_from_the_article():
    def news(text):
        return ProcessedRecord(raw_record_id=uuid4(), execution_id=uuid4(), source_id=uuid4(), record_type=RecordType.NEWS_ARTICLE, clean_text=text)
    records = [news("Acme wins an award for great service"), news("Acme recalls phones, clients furious"), news("Other news")]
    gateway, fake = llm({"Tones": {"texts": [{"id": 0, "tone": "positive", "quote": "great service"}, {"id": 1, "tone": "positive", "quote": "clients delighted"},
                                             {"id": 9, "tone": "negative", "quote": "x"}]}})
    r = read_tone(gateway, records, ["Acme", "Zeta"], execution_id=uuid4(), config_version=1)
    assert r.table == [{"competitor": "Acme", "articles": 2, "positive": 1, "neutral": 1, "negative": 0, "score": 0.5, "tone": "positive"}]
    assert len(r.findings[0].evidence) == 1 and "1 tone(s)" in r.limitations[1] and len(fake.requests) == 1
