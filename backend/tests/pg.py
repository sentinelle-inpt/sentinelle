"""Throwaway PostgreSQL databases for tests. Needs TEST_PG_ADMIN_URL, a superuser URL, for example
    postgresql+psycopg://sentinelle:sentinelle@127.0.0.1:5442/postgres      (docker compose up -d postgres)
Without it these tests are skipped locally; CI always sets it."""
import os
import uuid
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, make_url, text

ADMIN_URL = os.getenv("TEST_PG_ADMIN_URL", "")
needs_pg = pytest.mark.skipif(not ADMIN_URL, reason="TEST_PG_ADMIN_URL is not set")
APP_PASSWORD = "test-only"


@contextmanager
def temporary_database():
    """Yield (owner_url, app_url). The application role is a normal role: not owner, not superuser."""
    suffix = uuid.uuid4().hex[:10]
    name, role = f"test_{suffix}", f"test_app_{suffix}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
        c.execute(text(f"CREATE ROLE {role} LOGIN PASSWORD '{APP_PASSWORD}' NOSUPERUSER NOBYPASSRLS"))
    os.environ["APP_DB_ROLE"] = role
    owner = make_url(ADMIN_URL).set(database=name)
    try:
        yield (owner.render_as_string(hide_password=False),
               owner.set(username=role, password=APP_PASSWORD).render_as_string(hide_password=False))
    finally:
        os.environ.pop("APP_DB_ROLE", None)
        with admin.connect() as c:
            c.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
            c.execute(text(f"DROP ROLE {role}"))
        admin.dispose()
