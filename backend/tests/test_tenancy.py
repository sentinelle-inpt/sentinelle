"""Two organisations, two isolation layers. A new tenant-owned table is covered automatically."""
import uuid
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app import models as m
from app.core.db import Base
from app.core.tenancy import TenantError, TenantOwned, TenantSession, set_tenant
from app.migrate import upgrade

from .pg import needs_pg, temporary_database

OWNED = [mp.class_ for mp in Base.registry.mappers if issubclass(mp.class_, TenantOwned)]


@pytest.fixture(scope="module", params=["sqlite", pytest.param("postgresql", marks=needs_pg)])
def world(request, tmp_path_factory):
    """Both organisations with one row in every tenant-owned table."""
    def fill(app_url):
        engine = create_engine(app_url)
        make = sessionmaker(engine, class_=TenantSession, expire_on_commit=False, autoflush=False)
        orgs = [_populate(make, n) for n in ("a", "b")]
        return engine, make, orgs
    if request.param == "sqlite":
        url = f"sqlite:///{(tmp_path_factory.mktemp('t') / 't.db').as_posix()}"
        upgrade(url)
        yield fill(url)
    else:
        with temporary_database() as (owner, app):
            upgrade(owner)
            built = fill(app)
            yield built
            built[0].dispose()


def _populate(make, n):
    org, u, w, p, c, s, e, col, d, r, a, ent, pid = (uuid.uuid4() for _ in range(13))
    with make() as db:
        set_tenant(db, org, u)
        for batch in (
            [m.User(id=u, email=f"{n}@x.ma", password_hash="h"), m.Organisation(id=org, name=n)],
            [m.Membership(user_id=u, organisation_id=org), m.Workspace(id=w, name=n)],
            [m.WorkspaceMember(user_id=u, workspace_id=w), m.Project(id=p, workspace_id=w, name=n)],
            [m.ProjectConfig(id=c, project_id=p, version=1, settings={}), m.DataSource(id=s, project_id=p, name=n, url="u")],
            [m.Execution(id=e, project_id=p, config_id=c, config_version=1)],
            [m.Task(execution_id=e, task_type="x"), m.Collection(id=col, execution_id=e, status="x")],
            [m.DataRecord(id=d, collection_id=col, execution_id=e, source_url="u", record_type="x", fields={},
                          raw_storage_key="k", content_hash="h")],
            [m.ProcessedRecord(id=pid, execution_id=e, raw_record_id=d, record_type="x"),
             m.AnalysisResult(id=a, execution_id=e, config_id=c, config_version=1, analysis_type="x", payload={}),
             m.Report(id=r, execution_id=e, format="x", storage_key="k"),
             m.Entity(id=ent, project_id=p, entity_type="x", name=n),
             m.FxRate(day=date(2026, 12, 21), base="EUR", quote="MAD", rate=10.8, source="x")],
            [m.Observation(project_id=p, execution_id=e, processed_id=pid, entity_id=ent, metric="price", value=1,
                           observed_at=m.now())],
        ):
            db.add_all(batch)
            db.flush()
        _fill_the_rest(db)
        db.execute(m.report_results.insert().values(report_id=r, analysis_result_id=a))
        db.commit()
    return {"org": org, "user": u, "project": p, "workspace": w}


def _fill_the_rest(db):
    """One row in every tenant-owned table that has none yet, so that a new table needs no change here."""
    samples = {str: "x", int: 1, float: 1.0, bool: True, dict: {}, list: [], date: date(2026, 12, 21), bytes: b"x", object: {}, uuid.UUID: uuid.uuid4()}
    by_table = {mp.local_table.name: mp.class_ for mp in Base.registry.mappers}
    for table in Base.metadata.sorted_tables:
        model = by_table.get(table.name)
        if model not in OWNED or db.scalar(select(func.count()).select_from(model)):
            continue
        values = {}
        for column in table.columns:
            if column.name in ("id", "organisation_id") or column.default is not None or (column.nullable and not column.foreign_keys):
                continue
            if column.foreign_keys:
                values[column.name] = db.scalar(select(by_table[next(iter(column.foreign_keys)).column.table.name]).limit(1)).id \
                    if next(iter(column.foreign_keys)).column.table is not table else None
            else:
                kind = column.type.python_type
                values[column.name] = m.now() if kind is datetime else samples[kind]
        db.add(model(**values))
        db.flush()


@pytest.mark.parametrize("model", OWNED, ids=lambda x: x.__name__)
def test_orm_never_crosses_organisations(world, model):
    _, make, (a, b) = world
    with make() as db:
        set_tenant(db, b["org"])
        foreign = db.scalars(select(model)).one()              # b sees exactly its own row
        assert foreign.organisation_id == b["org"]
    with make() as db:
        set_tenant(db, a["org"])
        assert db.get(model, foreign.id) is None
        assert db.scalar(select(func.count()).select_from(select(model).subquery())) == 1
        assert db.query(model).filter(model.id == foreign.id).update({"id": foreign.id}) == 0
        assert db.query(model).filter(model.id == foreign.id).delete() == 0


def test_no_organisation_means_no_data(world):
    _, make, _ = world
    with make() as db, pytest.raises(TenantError):
        db.scalars(select(m.Project)).all()


def test_rows_cannot_be_written_for_another_organisation(world):
    _, make, (a, b) = world
    with make() as db:
        set_tenant(db, a["org"])
        db.add(m.Project(workspace_id=b["workspace"], organisation_id=b["org"], name="x"))
        with pytest.raises(TenantError):
            db.flush()
    with make() as db:
        set_tenant(db, a["org"])
        with pytest.raises(TenantError):
            set_tenant(db, b["org"])


@pytest.fixture
def pg(world):
    if world[0].dialect.name != "postgresql":
        pytest.skip("row-level security exists on PostgreSQL only")
    return world


def test_every_table_has_row_level_security(pg):
    engine = pg[0]
    with engine.connect() as c:
        enabled = {n for n, on in c.execute(text("SELECT relname, relrowsecurity FROM pg_class WHERE relkind = 'r' "
                                                 "AND relnamespace = 'public'::regnamespace")) if on}
    everything = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert everything - enabled == {"users"}      # a user may belong to several organisations


RAW = sorted(t.name for t in Base.metadata.sorted_tables if t.name != "users")


@pytest.mark.parametrize("table", RAW)
def test_raw_sql_is_isolated_too(pg, table):
    engine, _, (a, b) = pg
    with engine.connect() as c:
        assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0       # no organisation: nothing
        c.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": str(a["org"])})
        assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 1
        column = "id" if table == "organisations" else "organisation_id"
        if table != "report_analysis_results":
            assert c.execute(text(f"SELECT {column} FROM {table}")).scalar() == a["org"]
            assert c.execute(text(f"DELETE FROM {table} WHERE {column} = :o"), {"o": b["org"]}).rowcount == 0
        c.rollback()


def test_the_organisation_does_not_leak_through_the_pool(pg):
    engine, make, (a, _) = pg
    with make() as db:
        set_tenant(db, a["org"])
        assert db.scalar(select(func.count()).select_from(m.Project)) == 1
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM projects")).scalar() == 0


@needs_pg                                            # SQLite does not enforce the foreign keys that made this fail
def test_a_project_with_runs_can_be_deleted():
    from app.api.projects import delete_project
    with temporary_database() as (owner, app):
        upgrade(owner)
        engine = create_engine(app)
        make = sessionmaker(engine, class_=TenantSession, expire_on_commit=False, autoflush=False)
        ids = _populate(make, "a")                   # one row in every table, all from one project
        with make() as db:
            set_tenant(db, ids["org"], ids["user"])
            delete_project(db.get(m.Project, ids["project"]), db)
        with make() as db:
            set_tenant(db, ids["org"], ids["user"])
            for model in (m.Project, m.ProjectConfig, m.Execution, m.DataRecord, m.AnalysisResult):
                assert db.scalar(select(func.count()).select_from(model)) == 0
        engine.dispose()
