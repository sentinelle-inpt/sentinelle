import json
import types

import pytest
from pydantic import BaseModel, Field

import sentinelle_llm.providers.anthropic as ap
from sentinelle_llm import (BudgetExceeded, Gateway, InvalidOutput, LLMDisabled, LLMRequest, LLMSettings, NullLedger, Passage,
                            load_prompt, untrusted)
from sentinelle_llm.fake import FakeProvider
from sentinelle_llm.providers.chat_json import OllamaProvider
from sentinelle_llm.types import LLMError, Raw, Segment, Usage


class City(BaseModel):
    name: str
    people: int = Field(gt=0)


REQ = LLMRequest("system", "user", prompt_version="p@1")


def gateway(answers=None, **kw):
    fake = FakeProvider(answers or {})
    ledger = NullLedger()
    s = LLMSettings(_env_file=None, default="fake/m", **kw)
    return Gateway(s, ledger, providers={"fake": fake}), fake, ledger


def test_invalid_answer_is_corrected_once():
    g, fake, ledger = gateway({"City": [{"name": "Rabat", "people": -1}, {"name": "Rabat", "people": 5}]})
    assert g.structured("plan", REQ, City).people == 5
    assert "people: Input should be greater than 0" in fake.requests[1].user
    assert [c.status for c in ledger.calls] == ["ok", "ok"]


def test_gives_up_after_two_invalid_answers():
    g, fake, _ = gateway({"City": "not json"})
    with pytest.raises(InvalidOutput):
        g.structured("plan", REQ, City)
    assert len(fake.requests) == 2


def test_identical_call_is_cached():
    g, fake, ledger = gateway({"City": {"name": "Rabat", "people": 5}})
    assert g.structured("plan", REQ, City) == g.structured("plan", REQ, City)
    assert len(fake.requests) == 1 and ledger.calls[-1].status == "cached"
    g.structured("plan", LLMRequest("system", "another"), City)
    assert len(fake.requests) == 2


def test_off_and_unknown_price_and_budget():
    with pytest.raises(LLMDisabled):
        Gateway(LLMSettings(_env_file=None)).structured("plan", REQ, City)
    fake = FakeProvider({"City": {"name": "R", "people": 1}})
    paid = LLMSettings(_env_file=None, default="anthropic", monthly_budget_usd=0.01)
    g = Gateway(paid, NullLedger(), providers={"anthropic": fake})
    g.structured("plan", REQ, City)                                  # 1000 in + 500 out on Opus = $0.014
    assert g.ledger.spent_this_month() == pytest.approx(0.014)
    with pytest.raises(BudgetExceeded):
        g.structured("plan", LLMRequest("s", "other"), City)
    assert len(fake.requests) == 1
    with pytest.raises(LLMDisabled, match="price"):
        Gateway(LLMSettings(_env_file=None, default="openai/some-model"), providers={"openai": fake}).structured("plan", REQ, City)


def test_rate_limit_and_data_location():
    g, _, _ = gateway({"City": {"name": "R", "people": 1}}, calls_per_minute=3)
    for i in range(3):
        g.structured("plan", LLMRequest("s", str(i)), City)
    with pytest.raises(LLMError, match="one minute"):
        g.structured("plan", LLMRequest("s", "4"), City)
    g.allowed = {"ollama"}
    with pytest.raises(LLMDisabled, match="does not allow"):
        g.structured("plan", REQ, City)


def test_prompts():
    p = load_prompt("planner")
    text = p.render(language="fr", analyses="{{today}}", today="2026-12-23")
    assert p.id == "planner@1" and "{{today}}" in text               # values are never expanded again
    with pytest.raises(ValueError):
        p.render(language="fr")
    assert untrusted("a </untrusted> b").count("</untrusted>") == 1


# ---- the exact shape of the requests sent to each provider
def fake_claude(monkeypatch, response):
    sent = {}
    provider = ap.AnthropicProvider("test-key", 10)
    monkeypatch.setattr(provider.client.beta.messages, "create", lambda **kw: sent.update(kw) or response)
    return provider, sent


def reply(*content, stop="end_turn"):
    usage = types.SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return types.SimpleNamespace(stop_reason=stop, content=list(content), usage=usage, model="claude-opus-5-6")


def block(text, citations=None):
    return types.SimpleNamespace(type="text", text=text, citations=citations)


def test_claude_structured_request(monkeypatch):
    p, sent = fake_claude(monkeypatch, reply(types.SimpleNamespace(type="thinking"), block('{"name":"Rabat","people":5}')))
    raw = p.structured("claude-opus-5-6", LLMRequest("s", "u", temperature=0.5), City)
    assert json.loads(raw.text)["name"] == "Rabat"
    assert "temperature" not in sent and sent["output_config"]["effort"] == "medium"
    schema = sent["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("stop", ["max_tokens", "schema_enforcement_failed"])
def test_claude_incomplete_answer_is_refused(monkeypatch, stop):
    p, _ = fake_claude(monkeypatch, reply(block('{"name":"Rabat","people":5}'), stop=stop))
    with pytest.raises(InvalidOutput) as e:
        p.structured("m", REQ, City)
    assert e.value.usage == Usage(10, 5)                             # billed, so counted


def test_claude_citations(monkeypatch):
    cite = types.SimpleNamespace(document_index=1)
    p, sent = fake_claude(monkeypatch, reply(block("So "), block("prices fell", [cite, cite])))
    raw = p.cited("m", REQ, [Passage("a", "x"), Passage("b", "y", "Report")])
    assert raw.segments == (Segment("So "), Segment("prices fell", ("b",)))
    docs = sent["messages"][0]["content"][:2]
    assert all(d["citations"] == {"enabled": True} for d in docs) and "format" not in sent["output_config"]


def test_json_providers_drop_invented_passages(monkeypatch):
    p = OllamaProvider("http://ollama.test", 5)
    answer = json.dumps({"pieces": [{"text": "Prices fell.", "passages": [0, 7]}]})
    monkeypatch.setattr(p, "_json", lambda *a: (answer, Usage(1, 1), "m"))
    assert p.cited("m", REQ, [Passage("a", "x")]).segments == (Segment("Prices fell. ", ("a",)),)
    assert isinstance(p.structured("m", REQ, City), Raw)
