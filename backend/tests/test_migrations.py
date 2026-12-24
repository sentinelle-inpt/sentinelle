"""The schema can be built from zero, matches the models, and a v1 database keeps all its rows."""
import uuid

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app import models  # noqa: F401
from app.core.db import Base
from app.migrate import alembic_config, upgrade

from .pg import needs_pg, temporary_database


@pytest.fixture(params=["sqlite", pytest.param("postgresql", marks=needs_pg)])
def url(request, tmp_path):
    if request.param == "sqlite":
        yield f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    else:
        with temporary_database() as (owner, _):
            yield owner


def test_from_zero_matches_the_models_and_can_go_back(url):
    upgrade(url)
    engine = create_engine(url)
    with engine.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c), Base.metadata)
    # Search index on an expression that SQLite does not know: it lives in migration 0006 only.
    diff = [d for d in diff if not (d[0] == "remove_index" and d[1].name == "ix_document_chunks_words")]
    assert diff == []
    command.downgrade(alembic_config(url), "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()


def test_v1_database_is_upgraded_without_losing_rows(url):
    command.upgrade(alembic_config(url), "0001")
    engine = create_engine(url)
    pg = engine.dialect.name == "postgresql"
    ids = [uuid.uuid4() for _ in range(14)]
    v = [str(i) if pg else i.hex for i in ids]
    now = "CURRENT_TIMESTAMP"
    rows = {
        "users": [f"('{v[0]}','a@x.ma','A','h',{now})", f"('{v[1]}','b@x.ma','B','h',{now})"],
        "workspaces": [f"('{v[2]}','WA','individual')", f"('{v[3]}','WB','individual')"],
        "workspace_members (id,user_id,workspace_id,role)": [f"('{v[4]}','{v[0]}','{v[2]}','owner')", f"('{v[5]}','{v[1]}','{v[3]}','owner')"],
        "projects (id,workspace_id,name,description,industry,status,created_at,updated_at)":
            [f"('{v[6]}','{v[2]}','PA','','','active',{now},{now})", f"('{v[7]}','{v[3]}','PB','','','active',{now},{now})"],
        "project_configs (id,project_id,version,settings,created_at)": [f"('{v[8]}','{v[6]}',1,'{{}}',{now})"],
        "executions (id,project_id,config_id,config_version,status,stage,log,created_at)":
            [f"('{v[9]}','{v[6]}','{v[8]}',1,'completed','done','[]',{now})"],
        "tasks (id,execution_id,source_name,task_type,status,records,notes)":
            [f"('{v[10]}','{v[9]}','s','acquisition','succeeded',1,'[]')"],
        "collections (id,execution_id,status)": [f"('{v[11]}','{v[9]}','succeeded')"],
        "data_records (id,collection_id,execution_id,source_url,competitor,record_type,fields,raw_storage_key,content_hash,collected_at)":
            [f"('{v[12]}','{v[11]}','{v[9]}','u','Shop','product_offer','{{}}','k','h',{now})"],
        "processed_records (id,execution_id,raw_record_id,competitor,record_type,entity,price,currency,availability,"
        "clean_text,keywords,attributes,source_url)":
            [f"('{v[13]}','{v[9]}','{v[12]}','Shop','product_offer','Galaxy S26',8999,'MAD','in_stock','','[]','{{\"storage\": \"128 GB\"}}','u')"],
    }
    with engine.begin() as c:
        for table, values in rows.items():
            c.exec_driver_sql(f"INSERT INTO {table} VALUES {', '.join(values)}")
        c.execute(text("DROP TABLE alembic_version"))          # v1 never had Alembic
    engine.dispose()

    upgrade(url)
    upgrade(url)                                               # running it twice changes nothing

    engine = create_engine(url)
    with engine.connect() as c:
        for table, values in rows.items():
            assert c.execute(text(f"SELECT count(*) FROM {table.split()[0]}")).scalar() == len(values)
        org = {n: str(o).replace("-", "") for n, o in c.execute(text("SELECT name, organisation_id FROM projects"))}
        assert org == {"PA": ids[2].hex, "PB": ids[3].hex}     # one organisation per v1 workspace
        assert str(c.execute(text("SELECT organisation_id FROM tasks")).scalar()).replace("-", "") == ids[2].hex
        assert c.execute(text("SELECT count(*) FROM memberships")).scalar() == 2
        seen = c.execute(text("SELECT e.name, o.metric, o.value, o.variant FROM observations o "
                              "JOIN entities e ON e.id = o.entity_id ORDER BY o.metric")).all()
        assert [tuple(r) for r in seen] == [("Galaxy S26", "availability", 1.0, "128 GB"), ("Galaxy S26", "price", 8999.0, "128 GB")]
    engine.dispose()
