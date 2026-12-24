"""Database engine and session. PostgreSQL in production; SQLite for tests and the no-Docker mode."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings
from .tenancy import TenantSession

engine = create_engine(settings.database_url, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if settings.is_sqlite else {})
SessionLocal = sessionmaker(bind=engine, class_=TenantSession, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database() -> None:
    """Called when the API starts. The no-Docker mode migrates itself; PostgreSQL is migrated by a
    separate step (`python -m app.migrate`) under the owner role, which the API must not have."""
    if settings.is_sqlite:
        from ..migrate import upgrade
        upgrade(settings.database_url)
        return
    with engine.connect() as c:
        unsafe = c.execute(text(
            "SELECT rolsuper OR rolbypassrls OR EXISTS (SELECT 1 FROM pg_tables WHERE tablename = 'projects' "
            "AND tableowner = current_user) FROM pg_roles WHERE rolname = current_user")).scalar()
    if unsafe:
        message = "the API is connected with a role that bypasses row-level security (use sentinelle_app)"
        if settings.app_env == "production":
            raise RuntimeError(message)
        import logging
        logging.getLogger("sentinelle").warning(message)
