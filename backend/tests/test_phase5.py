"""Phase 5: queries, hostile input, dashboards, questions, analyses in a real run."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

import app.agents
import app.api.dashboards
import app.llm
from app import models as m
from app.core.tenancy import TenantSession, set_tenant
from app.migrate import upgrade
from app.semantic import QueryError, records_behind, run_query
from sentinelle_contracts import AttributeSpec, EntityType, ProjectConfig, SemanticQuery
from sentinelle_llm import Gateway, LLMSettings
from sentinelle_llm.fake import FakeProvider

from .pg import needs_pg, temporary_database

CFG = ProjectConfig(entity_types=[EntityType(attributes=[AttributeSpec(key="name"), AttributeSpec(key="price", label="Price", type="money", metric=True)])])
NOW = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)


def fill(db):
    """Shop A: 100 then 90 MAD; shop B: 10 EUR (rate 10) and a price in USD without any rate."""
    ids = {k: uuid.uuid4() for k in ("org", "w", "p", "cfg", "ex", "e")}
    set_tenant(db, ids["org"])
    rows = [("A", "MA", 100, "MAD", 8), ("A", "MA", 90, "MAD", 1), ("B", "FR", 10, "EUR", 1), ("B", "MA", 5, "USD", 1)]
    steps = [[m.Organisation(id=ids["org"], name="o")], [m.Workspace(id=ids["w"], name="w")],
             [m.Project(id=ids["p"], workspace_id=ids["w"], name="p"), m.FxRate(day=(NOW - timedelta(days=2)).date(), base="EUR", quote="MAD", rate=10, source="t")],
             [m.ProjectConfig(id=ids["cfg"], project_id=ids["p"], version=1, settings=CFG.model_dump(mode="json")),
              m.Entity(id=ids["e"], project_id=ids["p"], entity_type="product", name="Phone' --")],
             [m.Execution(id=ids["ex"], project_id=ids["p"], config_id=ids["cfg"], config_version=1)]]
    for i, (who, country, value, currency, days) in enumerate(rows):
        at, col, raw, pr = NOW - timedelta(days=days), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        steps += [[m.Collection(id=col, execution_id=ids["ex"], status="succeeded")],
                  [m.DataRecord(id=raw, collection_id=col, execution_id=ids["ex"], source_url=f"https://x/{i}", record_type="product_offer", fields={}, raw_storage_key="k", content_hash="h")],
                  [m.ProcessedRecord(id=pr, execution_id=ids["ex"], raw_record_id=raw, record_type="product_offer", source_url=f"https://x/{i}")],
                  [m.Observation(project_id=ids["p"], execution_id=ids["ex"], processed_id=pr, entity_id=ids["e"], competitor=who, country=country,
                                 metric="price", value=value, currency=currency, observed_at=at)]]
    for s in steps:
        db.add_all(s)
        db.flush()
    db.commit()
    return db.get(m.Project, ids["p"])


def ask(db, project, **q):
    return run_query(db, project, SemanticQuery(metric="price", **q))


@pytest.mark.parametrize("backend", ["sqlite", pytest.param("postgresql", marks=needs_pg)])
def test_queries_convert_group_and_survive_hostile_values(backend, tmp_path):
    def check(owner, url):
        upgrade(owner)
        engine = create_engine(url)
        make = sessionmaker(engine, class_=TenantSession, expire_on_commit=False, autoflush=False)
        with make() as db:
            mine = fill(db)
        with make() as other:
            fill(other)
        with make() as db:
            set_tenant(db, mine.organisation_id)
            r = ask(db, mine, by=["competitor"])
            assert {x["competitor"]: x["value"] for x in r.rows} == {"A": 95, "B": 100} and r.unit == "MAD" and "1 value(s) left out" in r.warnings[0]
            assert {x["competitor"]: x["value"] for x in ask(db, mine, by=["competitor"], aggregation="latest").rows}["A"] == 90
            assert {x["competitor"]: x["value"] for x in ask(db, mine, by=["competitor"], aggregation="count").rows}["A"] == 1
            assert len(ask(db, mine, by=["day"], range={"last_days": 5}).rows) == 1
            assert ask(db, mine, currency="EUR", filters=[{"field": "country", "value": ["FR"]}]).rows[0]["value"] == 10
            assert ask(db, mine, filters=[{"field": "competitor", "op": "not_in", "value": ["A"]}]).rows[0]["n"] == 1
            for evil in ("' OR '1'='1", "A'; DROP TABLE observations; --", "\\", "%", "A' UNION SELECT password_hash FROM users --"):
                assert ask(db, mine, filters=[{"field": "competitor", "value": [evil]}]).rows == []
            assert len(ask(db, mine, filters=[{"field": "entity", "value": ["Phone' --"]}], by=["competitor"]).rows) == 2
            assert db.scalar(select(func.count()).select_from(m.Observation)) == 4
            behind = records_behind(db, mine, SemanticQuery(metric="price", filters=[{"field": "competitor", "value": ["A"]}]))
            assert [x["source_url"] for x in behind] == ["https://x/1", "https://x/0"]
            with pytest.raises(QueryError, match="not measured"):
                run_query(db, mine, SemanticQuery(metric="password_hash"))
        engine.dispose()
    if backend == "sqlite":
        url = f"sqlite:///{(tmp_path / 't.db').as_posix()}"
        check(url, url)
    else:
        with temporary_database() as urls:
            check(*urls)


@pytest.mark.parametrize("bad", [{"metric": "price; DROP TABLE users"}, {"metric": "price", "by": ["id) FROM users --"]}, {"metric": "price", "sql": "SELECT 1"},
                                 {"metric": "price", "filters": [{"field": "organisation_id", "value": ["x"]}]}, {"metric": "price", "by": ["day", "week"]},
                                 {"metric": "price", "aggregation": "sum(1)"}, {"metric": "price", "filters": [{"field": "competitor", "op": "= 1 OR", "value": ["x"]}]}])
def test_the_api_refuses_anything_outside_the_vocabulary(client, login, bad):
    h = login("hostile@test.ma")
    pid = client.post("/api/projects", headers=h, json={"name": "Hostile", "config": {"objective": "x"}}).json()["id"]
    assert client.post(f"/api/projects/{pid}/query", headers=h, json=bad).status_code == 422


@pytest.fixture
def project(client, login):
    h = login("dash@test.ma")
    settings = {"objective": "x", "entity_types": [t.model_dump(mode="json") for t in CFG.entity_types]}
    pid = client.post("/api/projects", headers=h, json={"name": "Dash", "config": settings}).json()["id"]
    csv = b"name;price;currency;competitor;country;observed_on\n" + b"".join(
        f"P;{100 + i};MAD;{who};MA;2026-11-{i + 1:02}\n".encode() for i in range(20) for who in ("A", "B"))
    r = client.post(f"/api/projects/{pid}/imports", headers=h, files={"file": ("p.csv", csv)})
    assert r.status_code in (200, 201), r.text
    return h, f"/api/projects/{pid}"


def test_a_dashboard_is_made_edited_and_protected_from_overwrites(client, login, project):
    h, base = project
    d = client.post(f"{base}/dashboards", headers=h).json()
    assert d["version"] == 1 and {w["type"] for w in d["spec"]["widgets"]} == {"kpi", "bar", "heatmap", "line"}
    for w in d["spec"]["widgets"]:
        assert client.post(f"{base}/query", headers=h, json=w["query"]).status_code == 200
    spec = {**d["spec"], "title": "Mine", "widgets": d["spec"]["widgets"][:1]}
    url = f"{base}/dashboards/{d['id']}"
    assert client.put(url, headers=h, json={"spec": spec, "base_version": 1}).json()["version"] == 2
    assert client.put(url, headers=h, json={"spec": spec, "base_version": 1}).status_code == 409
    assert len(client.get(f"{url}?version=1", headers=h).json()["spec"]["widgets"]) == 7
    other = login("dash2@test.ma")
    assert client.get(url, headers=other).status_code == 404 and client.delete(url, headers=other).status_code == 404
    assert client.delete(url, headers=h).status_code == 204


def draft(**over):
    return {"metric": "price", "aggregation": "latest", "by": ["competitor"], "filters": [], "last_days": None, "title": "Prices", "type": "bar", **over}


def test_designer_and_questions_use_names_only(client, project, monkeypatch):
    h, base = project
    assert client.post(f"{base}/dashboards/design", headers=h, json={"question": "show prices"}).status_code == 409           # AI off
    s = LLMSettings(_env_file=None, default="fake/m")
    fake = FakeProvider({"DashboardDraft": {"title": "Watch", "widgets": [draft(), draft(metric="users", title="Bad")]},
                         "QuestionDraft": {"possible": True, "why_not": "", "title": "Prices", "type": "bar", "query": {k: v for k, v in draft().items() if k not in ("title", "type")}}})

    def gateway(db, p=None, r=None):
        return Gateway(s, app.llm.DbLedger(db, p, r), providers={"fake": fake})
    monkeypatch.setattr(app.agents, "gateway", gateway)
    monkeypatch.setattr(app.api.dashboards, "gateway", gateway)
    monkeypatch.setattr(app.api.dashboards, "llm_settings", lambda: s)
    run = client.post(f"{base}/dashboards/design", headers=h, json={"question": "show prices"}).json()
    done = client.get(f"/api/agent-runs/{run['id']}", headers=h).json()
    assert done["status"] == "done", done
    assert "users" in done["result"]["left_out"][0]
    made = client.get(f"{base}/dashboards/{done['result']['dashboard_id']}", headers=h).json()
    assert [w["title"] for w in made["spec"]["widgets"]] == ["Prices"]
    a = client.post(f"{base}/ask-data", headers=h, json={"question": "who is cheapest?"}).json()
    assert a["widget"]["type"] == "bar" and a["result"]["by"] == ["competitor"]


def test_a_run_with_every_analysis(client, project):
    h, base = project
    cfg = client.get(f"{base}/config", headers=h).json()["settings"]
    cfg["analysis"]["modules"] = ["competitor_comparison", "price_index", "promotions", "assortment", "sentiment", "anomalies", "forecast", "battlecards", "briefing"]
    r = client.put(f"{base}/config", headers=h, json=cfg)
    assert r.status_code == 200, r.text
    ex = client.post(f"{base}/executions", headers=h).json()
    done = client.get(f"/api/executions/{ex['id']}", headers=h).json()
    assert done["status"] == "completed", done
    got = {x["analysis_type"]: x["payload"] for x in client.get(f"/api/executions/{ex['id']}/results", headers=h).json()}
    assert set(got) == set(cfg["analysis"]["modules"])
    assert got["sentiment"]["summary"] == "The tone of the news was not read." and got["battlecards"]["table"]
    line = client.post(f"{base}/query", headers=h, json={"metric": "price", "by": ["day", "competitor"]}).json()
    assert len(line["rows"]) == 40 and line["unit"] == "MAD" and line["warnings"] == []
    row = got["competitor_comparison"]["table"][0]
    assert (row["A"], row["B"]) == (119, 119)                              # the last price, not the lowest of twenty days
    assert got["forecast"]["table"][0]["based_on_days"] == 20 and got["price_index"]["table"][0]["country"] == "MA"


def test_import_columns_for_country_and_currency_are_used(client, project):
    h, base = project
    csv = "name,price,currency,competitor,country,observed_on\nQ,10,EUR,A,FR,2026-11-01\nQ,10,EUR,A,FR,2026-11-02\nR,99,MAD,A,MA,2026-11-02\n"
    assert client.post(f"{base}/imports", headers=h, files={"file": ("q.csv", csv.encode())}).status_code == 201
    client.post(f"{base}/executions", headers=h)
    q = {"metric": "price", "currency": "EUR", "filters": [{"field": "entity", "value": ["Q"]}]}
    r = client.post(f"{base}/query", headers=h, json={**q, "by": ["country"]}).json()
    assert r["rows"] == [{"country": "FR", "value": 10, "n": 1}] and r["observations"] == 2          # an unchanged price is not a duplicate
    mixed = client.post(f"{base}/query", headers=h, json={"metric": "price", "by": ["day"]}).json()
    assert any("not the same at every date" in w for w in mixed["warnings"])
