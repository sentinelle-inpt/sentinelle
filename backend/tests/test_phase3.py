"""Phase 3: proposals, approval, schedules, drift, imports, keys."""
import http.server
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

import app.agents
import app.api.agents
import app.api.sources
import app.llm
import app.sources
from app import models as m
from app import scheduling
from app.core.db import SessionLocal
from app.core.tenancy import TenantSession, set_tenant
from app.migrate import upgrade
from sentinelle_contracts import ScheduleSpec
from sentinelle_llm import Gateway, LLMSettings
from sentinelle_llm.fake import FakeProvider

from .pg import needs_pg, temporary_database

UTC = timezone.utc


@pytest.fixture
def ai(monkeypatch):
    def on(**answers):
        fake, s = FakeProvider(answers), LLMSettings(_env_file=None, default="fake/m")
        for module in (app.api.agents, app.api.sources, app.sources):
            monkeypatch.setattr(module, "llm_settings", lambda: s)
        monkeypatch.setattr(app.agents, "gateway", lambda db, p=None, r=None: Gateway(s, app.llm.DbLedger(db, p, r), providers={"fake": fake}))
        return fake
    return on


def project(client, h, **config):
    config = {"objective": "Follow phone prices", "analysis": {"modules": ["competitor_comparison"]}, **config}
    return client.post("/api/projects", headers=h, json={"name": "P3", "config": config}).json()["id"]


def candidate(url, name="x"):
    return {"name": name, "url": url, "type": "static_page", "competitor": "Novatel", "country_iso2": "MA", "reason": "sells phones", "confidence": "high"}


def test_scout_proposes_ten_checked_addresses_and_collects_nothing(client, login, ai, demo_site):
    h = login("scout@test.ma")
    pid = project(client, h)
    urls = [f"{demo_site}/{p}" for p in ("novatel.html", "atlasmobile.html", "soukphone.html", "news.xml", "private/a.html", "missing.html")]
    urls += [f"{demo_site}/novatel.html?page={i}" for i in range(2, 8)]
    ai(ScoutDraft={"search_queries": [], "candidates": [candidate(u) for u in urls]})
    run = client.post(f"/api/projects/{pid}/scout", headers=h, json={"language": "en"}).json()
    assert client.get(f"/api/agent-runs/{run['id']}", headers=h).json()["status"] == "done"
    found = client.get(f"/api/projects/{pid}/proposals", headers=h).json()
    usable = [p for p in found if p["robots"] == "allowed" and p["reachable"]]
    assert len(usable) >= 10 and all(p["reason"] for p in found)
    by_url = {p["url"].removeprefix(demo_site): p for p in found}
    assert by_url["/private/a.html"]["robots"] == "blocked" and not by_url["/missing.html"]["reachable"]
    # nothing is a source until a person says so
    assert client.get(f"/api/projects/{pid}/sources", headers=h).json() == []
    assert client.post(f"/api/projects/{pid}/executions", headers=h).status_code == 422
    decide = f"/api/projects/{pid}/proposals/decide"
    refused = client.post(decide, headers=h, json={"approve": [by_url["/private/a.html"]["id"]]})
    assert refused.status_code == 422 and client.get(f"/api/projects/{pid}/sources", headers=h).json() == []
    body = {"approve": [by_url["/news.xml"]["id"]], "reject": [by_url["/novatel.html"]["id"]]}
    assert [s["source_type"] for s in client.post(decide, headers=h, json=body).json()] == ["rss_feed"]
    assert client.post(decide, headers=h, json=body).status_code == 409
    assert client.post(decide, headers=login("scout-other@test.ma"), json=body).status_code == 404


def test_imported_history_is_dated_and_read_once(client, login):
    h = login("import@test.ma")
    pid = project(client, h)
    csv = "name;price;currency;competitor;observed_on\nPhone A;1 000 MAD;MAD;Shop A;2026-09-01\nPhone A;900 MAD;MAD;Shop B;2026-10-01\n"
    r = client.post(f"/api/projects/{pid}/imports", headers=h, files={"file": ("history.csv", csv, "text/csv")})
    assert r.status_code == 201, r.text
    ex = client.post(f"/api/projects/{pid}/executions", headers=h).json()
    got = client.get(f"/api/executions/{ex['id']}/processed", headers=h).json()["items"]
    assert {(p["competitor"], p["price"], p["observed_at"][:10]) for p in got} == {("Shop A", 1000.0, "2026-09-01"), ("Shop B", 900.0, "2026-10-01")}
    assert client.get(f"/api/projects/{pid}/sources", headers=h).json()[0]["status"] == "imported"
    assert client.post(f"/api/projects/{pid}/executions", headers=h).status_code == 422       # already read
    bad = client.post(f"/api/projects/{pid}/imports", headers=h, files={"file": ("x.csv", "colour\nred", "text/csv")})
    assert bad.status_code == 422 and "column named" in bad.json()["detail"]
    sneaky = {"name": "x", "url": r.json()["url"], "source_type": "file"}
    assert client.post(f"/api/projects/{pid}/sources", headers=h, json=sneaky).status_code == 422


def test_keys_are_encrypted_and_never_returned(client, login):
    h = login("keys@test.ma")
    r = client.post("/api/credentials", headers=h, json={"name": "yt", "host": "api.example.com", "secret": "very-secret-value"})
    assert r.status_code == 201 and "very-secret" not in r.text + client.get("/api/credentials", headers=h).text
    assert client.get("/api/credentials", headers=login("keys-other@test.ma")).json() == []
    with SessionLocal() as db:
        stored = db.execute(text("SELECT secret FROM credentials WHERE name = 'yt'")).scalar()
    assert "very-secret" not in stored


# ---------------------------------------------------------------- schedules
@pytest.mark.parametrize("spec, after, expected", [
    ({"frequency": "daily", "hour": 6}, "2026-12-23T05:00", "2026-12-23T06:00"),
    ({"frequency": "daily", "hour": 6}, "2026-12-23T06:00", "2026-12-24T06:00"),
    ({"frequency": "weekly", "hour": 6, "weekday": 0}, "2026-12-23T07:00", "2026-12-28T06:00"),
    ({"frequency": "monthly", "hour": 6, "day": 28}, "2026-12-28T06:30", "2027-01-28T06:00"),
    ({"frequency": "hourly", "minute": 15}, "2026-12-23T07:20", "2026-12-23T08:15")])
def test_next_slot(spec, after, expected):
    got = scheduling.next_slot(ScheduleSpec(**spec), "UTC", datetime.fromisoformat(after).replace(tzinfo=UTC))
    assert got == datetime.fromisoformat(expected).replace(tzinfo=UTC)


def test_the_local_hour_survives_clock_changes():
    spec = ScheduleSpec(frequency="daily", hour=6)
    before = scheduling.next_slot(spec, "Europe/Paris", datetime(2026, 3, 28, 0, tzinfo=UTC))
    after = scheduling.next_slot(spec, "Europe/Paris", before + timedelta(hours=1))
    assert (before.hour, after.hour) == (5, 4)                                     # 06:00 in Paris both days
    night = ScheduleSpec(frequency="daily", hour=2, minute=30)                      # 02:30 does not exist on 29 March
    slots, at = [], datetime(2026, 3, 27, 12, tzinfo=UTC)
    for _ in range(3):
        at = scheduling.next_slot(night, "Europe/Paris", at)
        slots.append(at.date().day)
    assert slots == [28, 29, 30]


def test_schedule_runs_a_ready_project_and_explains_when_it_is_not(client, login, demo_site):
    h = login("sched@test.ma")
    pid = project(client, h)
    url = f"/api/projects/{pid}/schedule"
    assert client.get(url, headers=h).json() is None
    s = client.put(url, headers=h, json={"spec": {"frequency": "daily", "hour": 6}}).json()
    assert s["enabled"] and s["next_run_at"]

    def make_due():
        with SessionLocal() as db:
            org = db.execute(text("SELECT organisation_id FROM schedules WHERE project_id = :p"), {"p": pid.replace("-", "")}).scalar()
            from uuid import UUID
            set_tenant(db, UUID(str(org)))
            db.scalars(select(m.Schedule)).one().next_run_at = datetime.now(UTC) - timedelta(days=3)
            db.commit()
    make_due()
    assert scheduling.tick() == 0 and "Not started" in client.get(url, headers=h).json()["last_result"]
    client.post(f"/api/projects/{pid}/sources", headers=h, json={"name": "News", "url": f"{demo_site}/news.xml", "source_type": "rss_feed"})
    make_due()                                                                       # three missed days: one run
    assert scheduling.tick() == 1 and scheduling.tick() == 0
    runs = client.get(f"/api/projects/{pid}/executions", headers=h).json()
    assert [(r["trigger"], r["status"]) for r in runs] == [("schedule", "completed")]


@needs_pg
def test_two_workers_run_a_slot_once():
    import uuid
    now = datetime.now(UTC)
    with temporary_database() as (owner, url):
        upgrade(owner)
        engine = create_engine(url)
        make = sessionmaker(engine, class_=TenantSession, expire_on_commit=False, autoflush=False)
        org, w, p = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        with make() as db:
            set_tenant(db, org)
            for row in (m.Organisation(id=org, name="o"), m.Workspace(id=w, name="w"), m.Project(id=p, workspace_id=w, name="p"),
                        m.Schedule(project_id=p, spec={"frequency": "hourly"}, enabled=True, next_run_at=now - timedelta(minutes=1))):
                db.add(row)
                db.flush()
            db.commit()
        with engine.connect() as c:                                                 # no organisation is set
            assert c.execute(text("SELECT count(*) FROM schedules")).scalar() == 0
            assert [str(r[0]) for r in c.execute(text("SELECT due_organisations(now())"))] == [str(org)]
        gate = threading.Barrier(8)

        def worker(_):
            with make() as db:
                set_tenant(db, org)
                s = db.scalars(select(m.Schedule)).one()
                gate.wait()
                return scheduling.claim(db, s, now)
        with ThreadPoolExecutor(8) as pool:
            assert sum(pool.map(worker, range(8))) == 1
        engine.dispose()


# ---------------------------------------------------------------- drift, end to end
OLD = "".join(f"<li class='card'><b class='n'>Phone {i}</b><i class='p'>{i}00 MAD</i></li>" for i in range(1, 5))
NEW = OLD.replace("card", "tile").replace("class='n'", "class='title'").replace("class='p'", "class='cost'")


@pytest.fixture
def shop():
    class Page(http.server.BaseHTTPRequestHandler):
        body = OLD

        def do_GET(self):
            ok = self.path == "/shop"
            self.send_response(200 if ok else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f"<html><title>Shop</title><body><ul>{Page.body}</ul></body></html>".encode() if ok else b"")

        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Page, f"http://127.0.0.1:{server.server_address[1]}/shop"
    server.shutdown()


def css(item, name, price):
    return {"base_selector": item, "fields": [{"name": "name", "selector": name, "type": "text", "attribute": None},
                                              {"name": "price", "selector": price, "type": "text", "attribute": None}]}


@pytest.mark.browser
def test_a_changed_page_gets_new_rules_after_approval(client, login, ai, shop):
    page, url = shop
    ai(RulesDraft=[css("li.wrong", ".title", ".cost"), css("li.tile", ".title", ".cost")])
    h = login("drift@test.ma")
    pid = project(client, h)
    schema = {"baseSelector": "li.card", "fields": [{"name": "name", "selector": ".n", "type": "text"}, {"name": "price", "selector": ".p", "type": "text"}]}
    sid = client.post(f"/api/projects/{pid}/sources", headers=h, json={"name": "Shop", "url": url, "extraction_schema": schema}).json()["id"]

    def collect():
        ex = client.post(f"/api/projects/{pid}/executions", headers=h).json()
        return client.get(f"/api/executions/{ex['id']}/processed", headers=h).json()["total"]

    def health():
        return client.get(f"/api/projects/{pid}/sources/health", headers=h).json()[0]
    assert collect() == 4 and health()["score"] == 100
    page.body = NEW
    assert collect() == 0
    change = client.get(f"/api/projects/{pid}/changes", headers=h).json()[0]
    assert change["kind"] == "drift" and health()["drifted"] and health()["score"] < 100
    run = client.get(f"/api/agent-runs/{health()['rules_run']}", headers=h).json()
    assert run["status"] == "waiting" and run["question"]["payload"]["items"] == 4
    source = next(s for s in client.get(f"/api/projects/{pid}/sources", headers=h).json() if s["id"] == sid)
    assert source["extraction_schema"] == schema                                    # unchanged until approved
    decision = f"/api/agent-runs/{run['id']}/decision"
    assert client.post(decision, headers=login("drift-other@test.ma"), json={"approved": True}).status_code == 404
    assert client.post(decision, headers=h, json={"approved": True}).status_code == 200
    assert client.post(decision, headers=h, json={"approved": True}).status_code == 409
    assert not health()["drifted"] and collect() == 4


def test_crawl_settings_need_rules_and_survive_them(client, login, ai, demo_site):
    h = login("crawl@test.ma")
    pid = project(client, h)
    crawl = {"limit": 3}
    source = client.post(f"/api/projects/{pid}/sources", headers=h, json={
        "name": "Shop", "url": f"{demo_site}/novatel.html", "source_type": "static_page", "extraction_schema": {"crawl": crawl}}).json()
    assert client.post(f"/api/projects/{pid}/validate", headers=h).json()["valid"] is False      # pages to read, but no rules yet
    run = m.AgentRun(agent="extractor", input={"source_id": source["id"]}, state={}, project_id=UUID(pid))
    rules = {"name": "Shop", "baseSelector": "div.product", "fields": [{"name": "name", "selector": "h2", "type": "text"}]}
    with SessionLocal() as db:
        org = db.execute(text("SELECT organisation_id FROM projects WHERE id = :p"), {"p": pid.replace("-", "")}).scalar()
        set_tenant(db, UUID(str(org)))
        app.agents._apply_rules(db, run, {"approved": True, "rules": rules, "items": 4})
        db.commit()
    saved = client.get(f"/api/projects/{pid}/sources", headers=h).json()[0]["extraction_schema"]
    assert saved == {**rules, "crawl": crawl}
    assert client.post(f"/api/projects/{pid}/validate", headers=h).json()["valid"] is True
