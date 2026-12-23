"""Recurring collection. Beat ticks every minute; each due slot is claimed by one atomic update, so two workers never
run it twice, and slots missed while the system was off are run once, not once each."""
from __future__ import annotations

import logging
from calendar import monthrange
from datetime import datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from sentinelle_contracts import ScheduleSpec

from .core.db import SessionLocal
from .models import Execution, Project, Schedule
from .pipeline import start_execution, tenant_session
from .worker import celery_app

log = logging.getLogger("sentinelle.scheduling")
STUCK_AFTER = timedelta(hours=6)


def next_slot(spec: ScheduleSpec, tz: str, after: datetime) -> datetime:
    """First slot strictly after `after`, in UTC. The hour is local, so it stays the same when clocks change."""
    zone = ZoneInfo(tz)
    local = after.astimezone(zone).replace(tzinfo=None, second=0, microsecond=0)
    if spec.frequency == "hourly":
        moment = after.astimezone(timezone.utc).replace(second=0, microsecond=0)
        while True:                                                 # counted in UTC: no hour is skipped or doubled
            moment += timedelta(minutes=1)
            if moment.astimezone(zone).minute == spec.minute:
                return moment
    day = local.replace(hour=spec.hour, minute=spec.minute)
    for _ in range(800):
        fits = spec.frequency == "daily" or (spec.frequency == "weekly" and day.weekday() == spec.weekday) or (
            spec.frequency == "monthly" and day.day == min(spec.day, monthrange(day.year, day.month)[1]))
        slot = day.replace(tzinfo=zone).astimezone(timezone.utc)
        if fits and slot > after:
            return slot
        day += timedelta(days=1)
    raise ValueError("no next slot")


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def due_organisations(now: datetime) -> list[UUID]:
    """The scheduler belongs to no organisation. On PostgreSQL a function returns the identifiers, and nothing else."""
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            return [UUID(str(r[0])) for r in db.execute(text("SELECT due_organisations(:now)"), {"now": now})]
        rows = db.execute(text("SELECT DISTINCT organisation_id FROM schedules WHERE enabled AND next_run_at <= :now"),
                          {"now": now.astimezone(timezone.utc).replace(tzinfo=None).isoformat(" ")})
        return [UUID(str(r[0])) for r in rows]


def claim(db: Session, schedule: Schedule, now: datetime) -> bool:
    slot = schedule.next_run_at
    following = next_slot(ScheduleSpec(**schedule.spec), schedule.timezone, now)
    done = db.execute(update(Schedule).where(Schedule.id == schedule.id, Schedule.enabled, Schedule.next_run_at == slot)
                      .values(next_run_at=following, last_run_at=now).execution_options(synchronize_session=False))
    db.commit()
    db.refresh(schedule)
    return done.rowcount == 1  # type: ignore[attr-defined, no-any-return]


def run_due(db: Session, now: datetime) -> list[Execution]:
    from .api.projects import validation_errors
    from .configs import new_execution
    started = []
    for s in db.scalars(select(Schedule).where(Schedule.enabled, Schedule.next_run_at <= now)).all():
        if not claim(db, s, now):
            continue
        project = db.get(Project, s.project_id)
        if project is None:
            continue
        busy = db.scalar(select(func.count()).select_from(Execution).where(
            Execution.project_id == project.id, Execution.status.in_(["pending", "running"]), Execution.created_at > now - STUCK_AFTER))
        if busy:
            s.last_result = "Skipped: the previous run had not finished."
        elif project.status == "archived":
            s.last_result = "Skipped: the project is archived."
        elif errors := validation_errors(db, project):
            s.last_result = "Not started. " + " ".join(errors)
        else:
            started.append(new_execution(db, project, trigger="schedule"))
            s.last_result = "Started."
        db.commit()
    return started


@celery_app.task(name="schedules.tick")  # type: ignore[untyped-decorator]
def tick() -> int:
    now, count = datetime.now(timezone.utc), 0
    for org in due_organisations(now):
        try:
            with tenant_session(str(org)) as db:
                for ex in run_due(db, now):
                    start_execution(ex.id, ex.organisation_id)
                    count += 1
        except Exception:                                   # one organisation must not stop the others
            log.exception("schedules of organisation %s failed", org)
    return count
