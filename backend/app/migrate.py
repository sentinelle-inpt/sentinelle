"""Create or upgrade the database schema:  python -m app.migrate

Works from an empty database, from a v1 database (created by create_all, without Alembic: it is
recognised and marked as revision 0001), and from any later revision.
"""
from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

BACKEND = Path(__file__).resolve().parents[1]


def alembic_config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["url"] = url                      # not an ini option: '%' in passwords would break it
    return cfg


def upgrade(url: str, revision: str = "head") -> None:
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    cfg = alembic_config(url)
    if "projects" in tables and "alembic_version" not in tables:
        command.stamp(cfg, "0001")
    command.upgrade(cfg, revision)
    _grant(url)


def _grant(url: str) -> None:
    """Give the application role access to the data, but not to the schema. Safe to repeat."""
    role = os.getenv("APP_DB_ROLE", "sentinelle_app")
    engine = create_engine(url)
    try:
        if engine.dialect.name != "postgresql":
            return
        with engine.begin() as c:
            if not c.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role}).scalar():
                print(f"Role {role} does not exist: create it, then run this command again (see .env.example).")
                return
            name = engine.dialect.identifier_preparer.quote(role)
            c.execute(text(f"GRANT USAGE ON SCHEMA public TO {name}"))
            c.execute(text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {name}"))
            c.execute(text(f"REVOKE ALL ON alembic_version FROM {name}"))
    finally:
        engine.dispose()


if __name__ == "__main__":
    from .core.config import settings
    upgrade(settings.database_url)
    print("Database schema is up to date.")
