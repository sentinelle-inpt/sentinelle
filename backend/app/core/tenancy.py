"""Tenant isolation, layer 1: the data access layer.

Every session works for ONE organisation. `TenantSession`
  - adds `organisation_id = <current>` to every ORM select, update and delete on tenant-owned tables,
  - stamps new rows with it, and refuses rows of another organisation,
  - refuses to touch tenant-owned tables when no organisation is set (fail closed),
  - tells PostgreSQL which organisation is current, for layer 2: the row-level security policies.

Code that writes raw SQL or uses Core tables bypasses layer 1; layer 2 still protects it.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Connection, ForeignKey, event, text
from sqlalchemy.orm import (Mapped, ORMExecuteState, Session, SessionTransaction, declared_attr,
                            mapped_column, with_loader_criteria)


class TenantError(RuntimeError):
    pass


class TenantOwned:
    """Mixin for every table that holds an organisation's data."""

    @declared_attr
    def organisation_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(ForeignKey("organisations.id", ondelete="CASCADE"), index=True)


class TenantSession(Session):
    pass


def current_org(db: Session) -> uuid.UUID:
    org = db.info.get("org_id")
    if not isinstance(org, uuid.UUID):
        raise TenantError("no organisation is set on this session")
    return org


def set_tenant(db: Session, org_id: uuid.UUID | None, user_id: uuid.UUID | None = None) -> None:
    if db.info.get("org_id") not in (None, org_id):
        raise TenantError("a session cannot change organisation: open a new one")
    db.info["org_id"], db.info["user_id"] = org_id, user_id or db.info.get("user_id")
    if db.in_transaction():
        _announce(db, db.connection())


def _announce(db: Session, connection: Connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    org, user = db.info.get("org_id"), db.info.get("user_id")
    # `true` = for this transaction only, so a pooled connection never keeps the last tenant
    connection.execute(text("SELECT set_config('app.org_id', :o, true), set_config('app.user_id', :u, true)"),
                       {"o": str(org or ""), "u": str(user or "")})


@event.listens_for(TenantSession, "after_begin")
def _after_begin(session: Session, _t: SessionTransaction, connection: Connection) -> None:
    _announce(session, connection)


@event.listens_for(TenantSession, "do_orm_execute")
def _filter(state: ORMExecuteState) -> None:
    org: Any = state.session.info.get("org_id")
    if org is None:
        if any(issubclass(m.class_, TenantOwned) for m in state.all_mappers):
            raise TenantError("tenant-owned data was requested without an organisation")
        return
    if state.is_column_load:
        return
    state.statement = state.statement.options(
        with_loader_criteria(TenantOwned, lambda cls: cls.organisation_id == org, include_aliases=True))


@event.listens_for(TenantSession, "before_flush")
def _stamp(session: Session, *_: object) -> None:
    for obj in session.new | session.dirty | session.deleted:
        if isinstance(obj, TenantOwned):
            org = current_org(session)
            if obj.organisation_id is None and obj in session.new:
                obj.organisation_id = org
            elif obj.organisation_id != org:
                raise TenantError(f"{type(obj).__name__} belongs to another organisation")
