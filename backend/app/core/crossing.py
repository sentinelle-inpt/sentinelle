"""Background work belongs to no organisation, and row-level security hides every row from it. For each kind of work,
a database function run by the table owner answers one question: which organisations have something to do."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import text

from .db import SessionLocal

WORK = {      # name -> (PostgreSQL function, the same question for SQLite)
    "deliveries": ("organisations_with_deliveries", "SELECT DISTINCT organisation_id FROM deliveries WHERE status = 'pending' AND next_try_at <= :now"),
    "stalled_runs": ("organisations_with_stalled_runs", "SELECT DISTINCT organisation_id FROM agent_runs WHERE status IN ('running', 'pending') AND touched_at <= :now"),
}


def organisations(work: str, now: datetime) -> list[str]:
    function, sqlite = WORK[work]
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            return [str(r[0]) for r in db.execute(text(f"SELECT {function}(:now)"), {"now": now})]  # noqa: S608 - from WORK
        moment = now.astimezone(timezone.utc).replace(tzinfo=None).isoformat(" ")
        return [str(UUID(str(r[0]))) for r in db.execute(text(sqlite), {"now": moment})]
