"""Phase 6: alerts that arrive once, approvals and crashes, limits of agents, names joined by a person."""
import http.server
import json
import threading
from datetime import datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

import app.agents
import app.api.alerts
import app.llm
from app import models as m
from app.core.db import SessionLocal
from app.core.tenancy import set_tenant
from app.delivery import body_for, quiet_until, signature, tick
from sentinelle_agents import AGENTS
from sentinelle_agents.framework import AgentSpec, Budget
from sentinelle_llm import Gateway, LLMSettings, Segment
from sentinelle_llm.fake import FakeProvider

SECRET = "a-secret-of-the-receiver"


@pytest.fixture
def receiver():
    got, answers = [], []

    class Hook(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((dict(self.headers), self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(answers.pop(0) if answers else 200)
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hook)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/hook/very-secret-path", got, answers
    srv.shutdown()


@pytest.fixture
def space(client, login):
    def make(email):
        h = login(email)
        pid = client.post("/api/projects", headers=h, json={"name": "Watch", "config": {"objective": "x"}}).json()["id"]
        base = f"/api/projects/{pid}"

        def run(*rows):
            for s in client.get(f"{base}/sources", headers=h).json():
                client.delete(f"{base}/sources/{s['id']}", headers=h)
            csv = "name;price;currency;competitor\n" + "\n".join(rows)
            assert client.post(f"{base}/imports", headers=h, files={"file": ("p.csv", csv.encode())}).status_code == 201
            ex = client.post(f"{base}/executions", headers=h).json()
            assert client.get(f"/api/executions/{ex['id']}", headers=h).json()["status"] == "completed"
        return h, base, run
    return make


def due(minutes=0):
    with SessionLocal() as db:                       # time passes
        db.execute(text("UPDATE deliveries SET next_try_at = '2020-01-01 00:00:00.000000' WHERE status = 'pending'"))
        db.commit()


def test_a_price_drop_sends_one_signed_message_and_retries(client, space, receiver):
    url, got, answers = receiver
    h, base, run = space("alert@test.ma")
    c = client.post("/api/channels", headers=h, json={"name": "Hook", "kind": "webhook", "target": url, "secret": SECRET})
    assert c.status_code == 201 and "very-secret-path" not in c.text and c.json()["hint"] == "127.0.0.1"
    rule = {"name": "Price cuts", "spec": {"kind": "price_change", "direction": "down", "percent": 5}, "channel_ids": [c.json()["id"]]}
    assert client.post(f"{base}/alert-rules", headers=h, json=rule).status_code == 201
    run("Phone;1000;MAD;A", "Case;50;MAD;A")
    assert client.get(f"{base}/alerts", headers=h).json() == []
    run("Phone;800;MAD;A", "Case;40;MAD;A")
    (alert,) = client.get(f"{base}/alerts", headers=h).json()
    assert len(alert["hits"]) == 2 and client.get(f"{base}/alerts/unread", headers=h).json() == 1
    answers.append(500)
    tick()
    (d,) = client.get(f"{base}/alerts", headers=h).json()[0]["deliveries"]
    assert d["status"] == "pending" and d["attempts"] == 1 and "answered 500" in d["error"]
    tick()
    assert len(got) == 1                             # not before its time
    due()
    tick()
    tick()
    assert len(got) == 2 and client.get(f"{base}/alerts", headers=h).json()[0]["deliveries"][0]["status"] == "sent"
    headers, body = got[1]
    assert headers["X-Sentinelle-Signature"] == signature(SECRET, headers["X-Sentinelle-Timestamp"], body)
    assert json.loads(body)["lines"][-1] == "A: Phone -20.0% (1000 → 800 MAD)"
    run("Phone;800;MAD;A", "Case;40;MAD;A")
    assert len(client.get(f"{base}/alerts", headers=h).json()) == 1


def test_a_channel_cannot_reach_the_internal_network_nor_be_read_by_others(client, space, receiver):
    h, base, _ = space("chan@test.ma")
    for bad in ("http://169.254.169.254/latest", "http://localhost:6379/", "file:///etc/passwd", "http://10.0.0.1/"):
        assert client.post("/api/channels", headers=h, json={"name": "x", "kind": "slack", "target": bad}).status_code == 422
    assert client.post("/api/channels", headers=h, json={"name": "x", "kind": "webhook", "target": receiver[0]}).status_code == 422       # no secret
    c = client.post("/api/channels", headers=h, json={"name": "x", "kind": "slack", "target": receiver[0]}).json()
    other, base2, _ = space("chan2@test.ma")
    assert client.get("/api/channels", headers=other).json() == [] and client.post(f"/api/channels/{c['id']}/test", headers=other).status_code == 404
    rule = {"name": "r", "spec": {"kind": "new_item"}, "channel_ids": [c["id"]]}
    assert client.post(f"{base2}/alert-rules", headers=other, json=rule).status_code == 422
    assert client.post(f"/api/channels/{c['id']}/test", headers=h).status_code == 204 and b"This channel works" in receiver[1][0][1]


def test_quiet_hours_and_formats():
    zone, rule = ZoneInfo("Africa/Casablanca"), m.AlertRule(quiet_from=22, quiet_to=7)
    noon = datetime(2026, 7, 1, 12, tzinfo=zone)
    assert quiet_until(rule, zone, noon) == noon
    for night in (datetime(2026, 7, 1, 23, tzinfo=zone), datetime(2026, 7, 2, 3, tzinfo=zone)):
        assert quiet_until(rule, zone, night) == datetime(2026, 7, 2, 7, tzinfo=zone)
    msg = {"title": "T", "project": "<!channel>", "lines": ["<https://evil|click>"]}
    assert "<" not in body_for("slack", msg)["text"]
    assert body_for("teams", msg)["attachments"][0]["content"]["type"] == "AdaptiveCard"


@pytest.fixture
def ai(monkeypatch):
    s = LLMSettings(_env_file=None, default="fake/m")
    fake = FakeProvider({"Opinions": {"pairs": [{"id": 0, "answer": "same", "reason": "spelling"}]}},
                        cite=lambda req, p: [Segment(p[0].text, (p[0].id,)), Segment(" Sales will certainly double next year thanks to this excellent decision.")])
    monkeypatch.setattr(app.agents, "gateway", lambda db, p=None, r=None: Gateway(s, app.llm.DbLedger(db, p, r), providers={"fake": fake}))
    monkeypatch.setattr(app.api.alerts, "llm_settings", lambda: s)
    return fake


def read(client, h, run):
    return client.get(f"/api/agent-runs/{run['id']}", headers=h).json()


def test_a_report_waits_for_approval_through_a_restart(client, space, ai, receiver):
    h, base, run = space("writer@test.ma")
    client.post("/api/channels", headers=h, json={"name": "s", "kind": "slack", "target": receiver[0]})
    run("Phone;1000;MAD;A", "Phone;900;MAD;B")
    r = client.post(f"{base}/agents/report_writer", headers=h, json={"language": "en"}).json()
    waiting = read(client, h, r)
    assert waiting["status"] == "waiting" and waiting["question"]["payload"]["dropped"] == 1, waiting
    tick()
    assert receiver[1] == []
    calls = len(ai.requests)
    # The worker dies right after the answer was taken: the run stays "running" until it is found again.
    with SessionLocal() as db:
        db.execute(text("UPDATE agent_runs SET status = 'running', touched_at = '2020-01-01 00:00:00.000000' WHERE id = :i"), {"i": UUID(r["id"]).hex})
        db.commit()
    assert app.agents.recover() == 1
    assert read(client, h, r)["status"] == "waiting" and len(ai.requests) == calls        # asks again, writes nothing again
    client.post(f"/api/agent-runs/{r['id']}/decision", headers=h, json={"approved": True})
    done = read(client, h, r)
    assert done["status"] == "done" and done["result"]["sent_to"] == 1
    tick()
    assert len(receiver[1]) == 1 and b"double" not in receiver[1][0][1]
    assert client.post(f"/api/agent-runs/{r['id']}/decision", headers=h, json={"approved": True}).status_code == 409


def test_a_run_that_keeps_crashing_is_given_up(client, space, ai):
    h, base, run = space("crash@test.ma")
    run("Phone;1000;MAD;A", "Phone;900;MAD;B")
    r = client.post(f"{base}/agents/analyst", headers=h, json={}).json()
    with SessionLocal() as db:
        db.execute(text("UPDATE agent_runs SET status = 'running', restarts = 2, touched_at = '2020-01-01 00:00:00.000000' WHERE id = :i"), {"i": UUID(r["id"]).hex})
        db.commit()
    app.agents.recover()
    assert read(client, h, r)["status"] == "failed"


@pytest.mark.parametrize("change, reason", [
    ({"budget": Budget(seconds=240, tokens=1)}, "limit of 1 tokens"), ({"budget": Budget(seconds=-1)}, "time limit"), ({"tools": ()}, "not allowed to use 'findings'")])
def test_the_timeline_says_why_an_agent_was_stopped(client, space, ai, monkeypatch, change, reason):
    h, base, run = space(f"limit{len(reason)}@test.ma")
    run("Phone;1000;MAD;A", "Phone;900;MAD;B")
    spec = AGENTS["analyst"]
    twice = (*spec.steps, ("again", spec.steps[0][1]))
    monkeypatch.setitem(AGENTS, "analyst", AgentSpec(**{**vars(spec), "steps": twice, **change}))
    done = read(client, h, client.post(f"{base}/agents/analyst", headers=h, json={}).json())
    assert done["status"] == "failed" and reason in done["error"]
    assert done["steps"][-1]["kind"] == "error" and reason in done["steps"][-1]["detail"]["error"]


def test_a_person_joins_two_names_for_the_past_and_the_future(client, space, ai):
    h, base, run = space("match@test.ma")
    run("Galaxy Ultra Edition;100;MAD;A", "Galaxy Ultra Editon X;90;MAD;B")
    (review,) = client.get(f"{base}/match-reviews", headers=h).json()
    client.post(f"{base}/agents/matcher", headers=h, json={"language": "en"})
    (review,) = client.get(f"{base}/match-reviews", headers=h).json()
    assert review["opinion"] == "same" and review["status"] == "pending"                   # the AI joins nothing
    assert client.post(f"{base}/match-reviews/{review['id']}", headers=h, json={"same": True}).status_code == 200
    names = client.get(f"{base}/vocabulary", headers=h).json()["values"]["entity"]
    assert names == [review["name_a"]]
    run("Galaxy Ultra Edition;100;MAD;A", "Galaxy Ultra Editon X;90;MAD;B")
    assert client.get(f"{base}/vocabulary", headers=h).json()["values"]["entity"] == [review["name_a"]]
    assert client.get(f"{base}/match-reviews", headers=h).json() == []
    assert client.post(f"{base}/match-reviews/{review['id']}", headers=h, json={"same": False}).status_code == 409


def test_stalled_work_is_found_for_every_organisation(client, space):
    from app.core.crossing import organisations
    now = datetime.now(timezone.utc)
    assert organisations("deliveries", now - timedelta(days=9999)) == []
    with SessionLocal() as db:
        org = db.execute(text("SELECT organisation_id FROM projects LIMIT 1")).scalar()
        set_tenant(db, UUID(str(org)))
        db.add(m.Delivery(message={}, next_try_at=now - timedelta(days=9000)))
        db.commit()
    assert organisations("deliveries", now - timedelta(days=8000)) == [str(UUID(str(org)))]
