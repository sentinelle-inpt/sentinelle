"""Phase 2: from an objective to configuration version 1, with recorded model answers."""
import pytest

import app.agents
import app.api.agents
import app.llm
from sentinelle_agents.samples import plan_draft
from sentinelle_llm import Gateway, LLMSettings
from sentinelle_llm.fake import FakeProvider

OBJECTIVE = "Suivre les prix des ordinateurs portables au Maroc et en France"


@pytest.fixture
def ai(monkeypatch):
    """Turns the AI on with recorded answers. Returns the provider."""
    def switch_on(settings=None, **answers):
        fake = FakeProvider({"PlanDraft": plan_draft(), **answers})
        s = settings or LLMSettings(_env_file=None, default="fake/m")
        provider = s.default.split("/")[0]
        monkeypatch.setattr(app.api.agents, "llm_settings", lambda: s)
        monkeypatch.setattr(app.agents, "gateway", lambda db, p=None, r=None: Gateway(s, app.llm.DbLedger(db, p, r), providers={provider: fake}))
        monkeypatch.setattr("app.api.agents.validate_url", lambda u: u)
        return fake
    return switch_on


def plan(client, h):
    r = client.post("/api/plans", headers=h, json={"objective": OBJECTIVE, "language": "fr"})
    assert r.status_code == 202, r.text
    return client.get(f"/api/plans/{r.json()['id']}", headers=h).json()


def test_objective_becomes_version_1(client, login, ai):
    ai()
    h = login("planner@test.ma")
    p = plan(client, h)
    assert p["run"]["status"] == "done" and p["name"].startswith("Laptops")
    assert [s["kind"] for s in p["run"]["steps"]] == ["step", "llm", "step"]
    items = [{"suggestion_id": s["id"], "item": s["proposed"]} for s in p["suggestions"]]
    competitors = [i for i in items if i["item"]["kind"] == "competitor"]
    items.remove(competitors[0])                                                     # rejected
    competitors[1]["item"] = {**competitors[1]["item"], "name": "Shop B Maroc"}       # edited
    items.append({"item": {"kind": "keyword", "text": "soldes"}})                     # added
    r = client.post(f"/api/plans/{p['run']['id']}/project", headers=h, json={"name": "Portables", "items": items})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    cfg = client.get(f"/api/projects/{pid}/config", headers=h).json()
    assert cfg["version"] == 1 and cfg["settings"]["objective"] == OBJECTIVE
    assert [c["name"] for c in cfg["settings"]["competitors"]] == ["Shop B Maroc"]
    assert "soldes" in cfg["settings"]["collection"]["keywords"]
    assert len(client.get(f"/api/projects/{pid}/sources", headers=h).json()) == 2
    statuses = {s["status"] for s in client.get(f"/api/plans/{p['run']['id']}", headers=h).json()["suggestions"]}
    assert statuses == {"accepted", "rejected", "edited", "added"}
    again = client.post(f"/api/plans/{p['run']['id']}/project", headers=h, json={"name": "Twice", "items": []})
    assert again.status_code == 409


def test_contradictory_or_invalid_lines_are_explained(client, login, ai):
    ai()
    h = login("edit2@test.ma")
    p = plan(client, h)
    items = [{"suggestion_id": s["id"], "item": s["proposed"]} for s in p["suggestions"]]
    url = f"/api/plans/{p['run']['id']}/project"

    def changed(kind, **values):
        return [{**i, "item": {**i["item"], **values}} if i["item"]["kind"] == kind else i for i in items]
    r = client.post(url, headers=h, json={"name": "Bad", "items": changed("kpi", metric="profit")})
    assert r.status_code == 422 and "no longer measured" in r.json()["detail"]
    for bad in ({"countries": ["Maroc"]}, {"timezone": "Mars/Base"}, {"languages": ["french"]}):
        assert client.post(url, headers=h, json={"name": "Bad", "items": changed("scope", **bad)}).status_code == 422
    assert client.get("/api/projects", headers=h).json() == []
    assert client.post(url, headers=h, json={"name": "Good", "items": items}).status_code == 201


def test_ai_off_is_explained_and_templates_still_work(client, login, monkeypatch):
    monkeypatch.setattr(app.api.agents, "llm_settings", lambda: LLMSettings(_env_file=None))
    h = login("off@test.ma")
    r = client.post("/api/plans", headers=h, json={"objective": OBJECTIVE})
    assert r.status_code == 409 and "switched off" in r.json()["detail"]
    t = client.get("/api/templates", headers=h).json()[0]
    assert client.post("/api/projects", headers=h, json={"name": "From template", "config": t["config"]}).status_code == 201
    assert client.get("/api/llm/status", headers=h).json()["enabled"] is False


def test_spending_cap_stops_calls(client, login, ai):
    fake = ai(LLMSettings(_env_file=None, default="anthropic", monthly_budget_usd=0.01))
    h = login("cap@test.ma")
    assert plan(client, h)["run"]["cost_usd"] == pytest.approx(0.014)
    other = client.post("/api/plans", headers=h, json={"objective": OBJECTIVE + " 2"}).json()
    run = client.get(f"/api/agent-runs/{other['id']}", headers=h).json()
    assert run["status"] == "failed" and "budget of this month is used up" in run["error"]
    assert len(fake.requests) == 1
    assert client.get("/api/llm/status", headers=h).json()["spent_usd"] == pytest.approx(0.014)


def test_plan_of_someone_else_is_invisible(client, login, ai):
    ai()
    run = plan(client, login("owner2@test.ma"))["run"]["id"]
    other = login("other2@test.ma")
    assert client.get(f"/api/plans/{run}", headers=other).status_code == 404
    assert client.get("/api/agent-runs", headers=other).json() == []
