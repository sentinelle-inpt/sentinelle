"""The only way from a chart, or a model, to the data. A query is made of names from a list; it is checked here and
turned into one SQLAlchemy statement with bound parameters. Grouping and currency conversion happen in Python, once
for PostgreSQL and SQLite, on a bounded number of rows."""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from statistics import mean, median
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from sentinelle_contracts import ProjectConfig as Config
from sentinelle_contracts import SemanticQuery

from .configs import latest_config, read_settings
from .fx import fx_table
from .models import Entity, Observation, ProcessedRecord, Project

MAX_ROWS, MAX_GROUPS = 100_000, 500
COLUMNS = {"competitor": Observation.competitor, "entity": Entity.name, "variant": Observation.variant, "country": Observation.country}


class QueryError(ValueError):
    """In words for the user."""


class MetricInfo(BaseModel):
    key: str
    label: str
    type: str                                                   # money, number, quantity, share


class Result(BaseModel):
    query: SemanticQuery
    by: list[str]
    rows: list[dict[str, Any]]                                  # one key per dimension, `value`, `n` (offers behind it)
    unit: str | None = None
    observations: int = 0
    warnings: list[str] = []


def settings_of(db: Session, project: Project) -> Config:
    cfg = latest_config(db, project)
    return read_settings(cfg) if cfg else Config()


def metrics_of(cfg: Config) -> dict[str, MetricInfo]:
    out = {a.key: MetricInfo(key=a.key, label=a.label or a.key, type=a.type) for t in cfg.entity_types for a in t.attributes if a.metric}
    out["availability"] = MetricInfo(key="availability", label="Availability", type="share")
    return out


def dimension_values(db: Session, project_id: UUID) -> dict[str, list[str]]:
    out = {}
    for name, column in COLUMNS.items():
        rows = db.scalars(select(column).select_from(Observation).join(Entity, Entity.id == Observation.entity_id)
                          .where(Observation.project_id == project_id, column.is_not(None)).distinct().order_by(column).limit(300))
        out[name] = [str(v) for v in rows]
    return out


def _select(q: SemanticQuery, project_id: UUID, cfg: Config, *columns: Any) -> Select[Any]:
    known = metrics_of(cfg)
    if q.metric not in known:
        raise QueryError(f"'{q.metric}' is not measured in this project. Choose: {', '.join(sorted(known))}.")
    zone = ZoneInfo(cfg.collection.timezone)
    stmt = (select(*columns).select_from(Observation).join(Entity, Entity.id == Observation.entity_id)
            .where(Observation.project_id == project_id, Observation.metric == q.metric, Observation.value.is_not(None)))
    for f in q.filters:
        column = COLUMNS[f.field]
        stmt = stmt.where(column.in_(f.value) if f.op == "in" else column.is_(None) | column.not_in(f.value))
    start, end = q.range.bounds(datetime.now(zone).date())
    if start:
        stmt = stmt.where(Observation.observed_at >= _midnight(start, zone))
    if end:
        stmt = stmt.where(Observation.observed_at < _midnight(end + timedelta(days=1), zone))
    return stmt


def _midnight(day: date, zone: ZoneInfo) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)


def _period(kind: str, day: date) -> str:
    if kind == "week":
        day -= timedelta(days=day.weekday())
    elif kind == "month":
        day = day.replace(day=1)
    return day.isoformat()


def _mix_changes(by: list[Any], groups: dict[tuple[str | None, ...], list[tuple[tuple[Any, ...], float]]]) -> bool:
    """An average over time moves when a dear product joins it, even if no price changed."""
    period = next((i for i, d in enumerate(by) if d in ("day", "week", "month")), None)
    if period is None:
        return False
    seen: dict[tuple[str | None, ...], set[frozenset[Any]]] = defaultdict(set)
    for key, values in groups.items():
        seen[key[:period] + key[period + 1:]].add(frozenset(s for s, _ in values))
    return any(len(sets) > 1 for sets in seen.values())


AGGREGATE: dict[str, Callable[[list[float]], float]] = {"avg": mean, "min": min, "max": max, "median": median}


def run_query(db: Session, project: Project, q: SemanticQuery, cfg: Config | None = None) -> Result:
    cfg = cfg or settings_of(db, project)
    zone, kind = ZoneInfo(cfg.collection.timezone), metrics_of(cfg).get(q.metric)
    o = Observation
    rows = db.execute(_select(q, project.id, cfg, o.competitor, Entity.name, o.variant, o.country, o.observed_at, o.value, o.unit, o.currency)
                      .order_by(o.observed_at).limit(MAX_ROWS + 1)).all()
    if len(rows) > MAX_ROWS:
        raise QueryError(f"This question covers more than {MAX_ROWS:,} measurements. Choose a shorter period or add a filter.")
    money, warnings = kind is not None and kind.type == "money", []
    target = q.currency or cfg.analysis.currency
    fx = fx_table(db, cfg.analysis.max_rate_age_days) if money and any(r.currency not in (None, target) for r in rows) else None
    units = Counter(r.unit for r in rows if r.unit)
    unit = units.most_common(1)[0][0] if units else None
    lost = 0
    groups: dict[tuple[str | None, ...], list[tuple[tuple[Any, ...], float]]] = defaultdict(list)
    for r in rows:
        moment = r.observed_at if r.observed_at.tzinfo else r.observed_at.replace(tzinfo=timezone.utc)
        value = r.value
        if money and r.currency and r.currency != target:
            c = fx.convert(value, r.currency, target, moment.date()) if fx else None
            if c is None:
                lost += 1
                continue
            value = c.amount
        elif not money and unit and r.unit and r.unit != unit:
            lost += 1
            continue
        day = moment.astimezone(zone).date()
        known = {"competitor": r.competitor, "entity": r.name, "variant": r.variant, "country": r.country}
        groups[tuple(known[d] if d in known else _period(d, day) for d in q.by)].append(((r.competitor, r.name, r.variant, r.country), value))
    if lost:
        warnings.append(f"{lost} value(s) left out: " + (f"no recent exchange rate to {target}." if money else f"not expressed in {unit}."))
    out = []
    for key, values in groups.items():
        offers = {s for s, _ in values}
        if q.aggregation == "count":
            value = float(len(offers))                           # offers, not measurements: ten runs do not make ten products
        elif q.aggregation == "latest":
            last: dict[Any, float] = dict(values)
            value = mean(last.values())                          # rows are in date order: the last value of each offer wins
        else:
            value = AGGREGATE[q.aggregation]([v for _, v in values])
        if kind and kind.type == "share" and q.aggregation != "count":
            value *= 100
        labels: dict[str, Any] = dict(zip(q.by, key, strict=True))
        out.append({**labels, "value": round(value, 4), "n": len(offers)})
    out.sort(key=lambda r: tuple(str(r[d] or "") for d in q.by))
    if q.aggregation in ("avg", "median") and _mix_changes(q.by, groups):
        warnings.append("The offers behind this line are not the same at every date, so part of the movement comes from that. "
                        "Split by entity, or filter one item, to see real price changes.")
    if len(out) > MAX_GROUPS:
        raise QueryError(f"The result has {len(out):,} groups; a chart can show {MAX_GROUPS}. Add a filter or use a longer period.")
    if q.aggregation == "count":
        unit = None
    elif money:
        unit = target
    elif kind and kind.type == "share":
        unit = "%"
    return Result(query=q, by=list(q.by), rows=out, unit=unit, observations=len(rows) - lost, warnings=warnings)


def records_behind(db: Session, project: Project, q: SemanticQuery, limit: int = 100) -> list[dict[str, Any]]:
    """The records a chart was made from, newest first."""
    o, p = Observation, ProcessedRecord
    stmt = _select(q, project.id, settings_of(db, project), o.competitor, Entity.name, o.variant, o.country, o.observed_at, o.value, o.unit, o.currency,
                   o.execution_id, p.raw_record_id, p.source_url).join(p, p.id == o.processed_id)
    return [{"competitor": r.competitor, "entity": r.name, "variant": r.variant, "country": r.country, "observed_at": r.observed_at, "value": r.value,
             "unit": r.currency or r.unit, "execution_id": r.execution_id, "raw_record_id": r.raw_record_id, "source_url": r.source_url}
            for r in db.execute(stmt.order_by(o.observed_at.desc()).limit(limit))]
