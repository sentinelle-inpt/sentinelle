"""Execution pipeline (owner: M1) — the glue between the database and the data-engine stages.

    start_execution(id) -> chain( acquire -> process -> analyse -> report )

Each task: load inputs from the DB -> call ONE pure data-engine function -> save outputs.
The stages themselves (M3, M4, M5, M6) never touch the database.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from celery import chain
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_engine.acquisition import run_acquisition
from data_engine.acquisition.extraction import Profile
from data_engine.analytics import Point, in_scope, run_analyses
from data_engine.common.storage import get_storage
from data_engine.processing import process_records
from data_engine.reporting import render_csv, render_pdf
from sentinelle_agents.sentiment import read_tone
from sentinelle_llm import LLMError
from sentinelle_contracts import (AnalysisType, AnalysisResult as AnalysisResultModel, ExtractedRecord,
                                  ProcessedRecord as ProcessedModel, QualityReport, RecordType, SourceSpec, SourceType, TaskOutcome, TaskStatus)

from .configs import read_settings
from .core.db import SessionLocal
from .core.tenancy import set_tenant
from .credentials import unlocked
from .delivery import watch
from .fx import fx_table
from .llm import gateway, llm_settings
from .matching import aliases, ask
from .models import (AnalysisResult, Collection, DataRecord, DataSource, Entity, Execution, Observation, ProcessedRecord,
                     Project, ProjectConfig, Report, Task)
from .sources import note_changes, propose_new_rules
from .worker import celery_app

log = logging.getLogger("sentinelle.pipeline")


def _now():
    return datetime.now(timezone.utc)


@contextmanager
def tenant_session(organisation_id: str) -> Iterator[Session]:
    """Workers have no logged-in user: the organisation travels with the task."""
    with SessionLocal() as db:
        set_tenant(db, UUID(organisation_id))
        yield db


class Cancelled(Exception):
    pass


def _stage(db, ex: Execution, stage: str, message: str) -> None:
    db.refresh(ex)
    if ex.status == "cancelled":
        raise Cancelled()
    ex.stage, ex.status = stage, "running"
    ex.started_at = ex.started_at or _now()
    ex.log = [*(ex.log or []), f"{_now():%H:%M:%S} {message}"]
    db.commit()


def _fail(execution_id: UUID, organisation_id: str, err: Exception) -> None:
    with tenant_session(organisation_id) as db:
        ex = db.get(Execution, execution_id)
        if ex and ex.status != "cancelled":
            ex.status, ex.error, ex.finished_at = "failed", f"{type(err).__name__}: {err}"[:2000], _now()
            ex.log = [*(ex.log or []), f"{_now():%H:%M:%S} FAILED at stage {ex.stage}: {err}"]
            db.commit()
    log.exception("execution %s failed", execution_id)


def _to_processed_model(p: ProcessedRecord) -> ProcessedModel:
    return ProcessedModel(processed_id=p.id, raw_record_id=p.raw_record_id, execution_id=p.execution_id,
                          source_id=p.source_id or p.raw_record_id, competitor=p.competitor,
                          record_type=p.record_type, entity_type=p.entity_type, entity=p.entity,
                          variant=p.variant or (p.attributes or {}).get("storage"), country=p.country,
                          observed_at=_utc(p.observed_at) or _now(), metrics=p.metrics or {}, price=p.price, currency=p.currency,
                          availability=p.availability, clean_text=p.clean_text, language=p.language,
                          keywords=p.keywords or [], attributes=p.attributes or {}, source_url=p.source_url)


def _utc(d: datetime | None) -> datetime | None:
    """SQLite forgets the timezone: everything is stored in UTC."""
    return d.replace(tzinfo=timezone.utc) if d and d.tzinfo is None else d


def _source_facts(spec: SourceSpec | None, fields: dict[str, Any]) -> dict[str, Any]:
    if spec is None:
        return {}
    facts: dict[str, Any] = {"country": spec.country, "currency": spec.currency, "entity_type": spec.entity_type}
    if spec.source_type == SourceType.FILE:             # each row of an import may name its own country and currency
        for name, length in (("country", 2), ("currency", 3)):
            code = str(fields.get(name) or "").strip().upper()
            if len(code) == length and code.isascii() and code.isalpha():
                facts[name] = code
    if spec.entity_type:                  # an API or feed that lists entities is treated like a page that does
        facts["record_type"] = RecordType.PRODUCT_OFFER
    return facts


def _observe(db: Session, ex: Execution, records: list[ProcessedModel], entities: dict[tuple[str, str], Entity]) -> None:
    """Turn each record into one row per measured value, linked to a stable entity."""
    for p in records:
        if p.record_type != RecordType.PRODUCT_OFFER or not p.entity or not p.entity_type:
            continue
        key = (p.entity_type, p.entity[:300])
        if key not in entities:
            entities[key] = Entity(project_id=ex.project_id, entity_type=key[0], name=key[1])
            db.add(entities[key])
            db.flush()
        common = {"project_id": ex.project_id, "execution_id": ex.id, "processed_id": p.processed_id,
                  "entity_id": entities[key].id, "variant": p.variant, "competitor": p.competitor,
                  "country": p.country, "observed_at": p.observed_at}
        for metric, m in p.metrics.items():
            db.add(Observation(**common, metric=metric, value=m.value, unit=m.unit, currency=m.currency))
        if p.availability:
            db.add(Observation(**common, metric="availability", text_value=p.availability,
                               value=None if p.availability == "unknown" else float(p.availability == "in_stock")))


def _history(db: Session, ex: Execution) -> list[Point]:
    """Prices of the last year, this run left out: the current values are compared with them."""
    rows = db.execute(select(Observation.competitor, Entity.name, Observation.variant, Observation.country, Observation.currency,
                             Observation.observed_at, Observation.value).join(Entity, Entity.id == Observation.entity_id)
                      .where(Observation.project_id == ex.project_id, Observation.metric == "price", Observation.value.is_not(None),
                             Observation.execution_id != ex.id, Observation.observed_at >= _now() - timedelta(days=365)))
    return [Point(c, name, variant, country, currency, _utc(at) or at, value) for c, name, variant, country, currency, at, value in rows]


def _tone(db: Session, ex: Execution, cfg: Any, records: list[ProcessedModel]) -> list[AnalysisResultModel]:
    """Needs a model. Without one, or if it fails, the run goes on and says so."""
    if AnalysisType.SENTIMENT not in cfg.analysis.modules:
        return []
    names = sorted({c.name for c in cfg.competitors} | {p.competitor for p in records if p.competitor and p.record_type == RecordType.PRODUCT_OFFER})
    try:
        llm_settings().model_for("classify")                 # say that the AI is off, even when there is no news
        return [read_tone(gateway(db, ex.project_id), records, names, execution_id=ex.id, config_version=ex.config_version)]
    except LLMError as e:
        return [AnalysisResultModel(analysis_type=AnalysisType.SENTIMENT, execution_id=ex.id, config_version=ex.config_version,
                                    summary="The tone of the news was not read.", limitations=[str(e)])]


# --------------------------------------------------------------------------- stage 1: acquisition (M3)
@celery_app.task(name="pipeline.acquire")
def acquire(execution_id: str, organisation_id: str) -> str:
    eid = UUID(execution_id)
    try:
        with tenant_session(organisation_id) as db:
            ex = db.get(Execution, eid)
            _stage(db, ex, "acquisition", "acquisition started")
            cfg = read_settings(db.get(ProjectConfig, ex.config_id))
            existing = set(db.scalars(select(DataSource.id).where(DataSource.project_id == ex.project_id)))
            specs = [s for s in cfg.sources or [] if s.source_id in existing]     # a deleted source is not collected
            out = run_acquisition(specs, execution_id=ex.id, project_id=ex.project_id,
                                  config_version=ex.config_version, storage=get_storage(),
                                  objective=cfg.objective, max_items=cfg.collection.max_items_per_source,
                                  credentials=unlocked(db))
            collections: dict[UUID, Collection] = {}
            for t in out.tasks:
                db.add(Task(execution_id=ex.id, source_id=t.source_id, source_name=t.source_name,
                            task_type="acquisition", status=t.status.value, connector=t.connector,
                            records=t.records, error=t.error, notes=t.notes,
                            started_at=t.started_at, finished_at=t.finished_at))
                mine = [r for r in out.records if r.source_id == t.source_id]
                col = Collection(execution_id=ex.id, source_id=t.source_id, status=t.status.value,
                                 profile=vars(Profile.of([r.fields for r in mine])) if t.status.value in ("succeeded", "partial") else None,
                                 screenshot_key=next((r.screenshot_key for r in mine if r.screenshot_key), None))
                db.add(col)
                collections[t.source_id] = col
            db.flush()
            for r in out.records:
                db.add(DataRecord(id=r.record_id, collection_id=collections[r.source_id].id, execution_id=ex.id,
                                  source_id=r.source_id, source_url=r.source_url, competitor=r.competitor,
                                  record_type=r.record_type.value, fields=r.fields,
                                  raw_storage_key=r.raw_storage_key, screenshot_key=r.screenshot_key,
                                  content_hash=r.content_hash, collected_at=r.collected_at))
            ex.log = [*(ex.log or []), *out.log, f"{_now():%H:%M:%S} acquisition: {len(out.records)} records"]
            drifted = note_changes(db, ex, collections, {s.source_id: s for s in specs})
            db.commit()
            propose_new_rules(db, ex.project_id, drifted)
        return execution_id
    except Cancelled:
        raise
    except Exception as e:
        _fail(eid, organisation_id, e)
        raise


# --------------------------------------------------------------------------- stage 2: processing (M4)
@celery_app.task(name="pipeline.process")
def process(execution_id: str, organisation_id: str) -> str:
    eid = UUID(execution_id)
    try:
        with tenant_session(organisation_id) as db:
            ex = db.get(Execution, eid)
            _stage(db, ex, "processing", "processing started")
            cfg = read_settings(db.get(ProjectConfig, ex.config_id))
            specs = {s.source_id: s for s in cfg.sources or []}
            rows = db.scalars(select(DataRecord).where(DataRecord.execution_id == eid)).all()
            raw = [ExtractedRecord(record_id=r.id, execution_id=eid, project_id=ex.project_id,
                                   config_version=ex.config_version, source_id=r.source_id or r.id,
                                   source_url=r.source_url, competitor=r.competitor, fields=r.fields, raw_storage_key=r.raw_storage_key, collected_at=_utc(r.collected_at),
                                   content_hash=r.content_hash, **{"record_type": r.record_type, **_source_facts(specs.get(r.source_id), r.fields)}) for r in rows]
            entities = {(e.entity_type, e.name): e for e in db.scalars(select(Entity).where(Entity.project_id == ex.project_id))}
            known: dict[str, list[str]] = {}
            for kind, name in entities:
                known.setdefault(kind, []).append(name)
            joined = aliases(db, ex.project_id)
            for kind, names in joined.items():                 # still recognised, then renamed
                known.setdefault(kind, []).extend(n for n in names if n not in known[kind])
            started = _now()
            out = process_records(raw, default_currency=cfg.analysis.currency, entity_types=cfg.entity_types, known=known, aliases=joined)
            for p in out.records:
                db.add(ProcessedRecord(id=p.processed_id, execution_id=eid, raw_record_id=p.raw_record_id,
                                       source_id=p.source_id, competitor=p.competitor, record_type=p.record_type.value,
                                       entity_type=p.entity_type, entity=(p.entity or "")[:300] or None, variant=p.variant,
                                       country=p.country, observed_at=p.observed_at,
                                       metrics={k: m.model_dump() for k, m in p.metrics.items()},
                                       price=p.price, currency=p.currency,
                                       availability=p.availability, clean_text=p.clean_text, language=p.language,
                                       keywords=p.keywords, attributes=p.attributes, source_url=p.source_url))
            db.flush()
            _observe(db, ex, out.records, entities)
            fresh: dict[str, set[str]] = {}
            for p in out.records:
                if p.entity and p.entity_type and p.entity not in known.get(p.entity_type, []):
                    fresh.setdefault(p.entity_type, set()).add(p.entity)
            asked = ask(db, ex.project_id, cfg.entity_types, fresh, known)
            ex.quality = out.quality.model_dump()
            db.add(Task(execution_id=eid, source_name="All records", task_type="processing", status="succeeded",
                        records=len(out.records), notes=out.quality.warnings, started_at=started, finished_at=_now()))
            ex.log = [*ex.log, f"{_now():%H:%M:%S} processing: {len(out.records)} records, "
                               f"{out.quality.duplicates_removed} duplicates removed"
                               + (f", {asked} pair(s) of similar names to review" if asked else "")]
            db.commit()
        return execution_id
    except Cancelled:
        raise
    except Exception as e:
        _fail(eid, organisation_id, e)
        raise


# --------------------------------------------------------------------------- stage 3: analysis (M5)
@celery_app.task(name="pipeline.analyse")
def analyse(execution_id: str, organisation_id: str) -> str:
    eid = UUID(execution_id)
    try:
        with tenant_session(organisation_id) as db:
            ex = db.get(Execution, eid)
            _stage(db, ex, "analysis", "analysis started")
            cfg = read_settings(db.get(ProjectConfig, ex.config_id))
            today = _now().astimezone(ZoneInfo(cfg.collection.timezone)).date()
            everything = [_to_processed_model(p) for p in
                          db.scalars(select(ProcessedRecord).where(ProcessedRecord.execution_id == eid))]
            current = in_scope(everything, cfg.collection, today)
            prev_ex = db.scalar(select(Execution).where(
                Execution.project_id == ex.project_id, Execution.id != eid,
                Execution.status.in_(["completed", "partially_completed"]),
                Execution.created_at < ex.created_at).order_by(Execution.created_at.desc()).limit(1))
            previous = in_scope([_to_processed_model(p) for p in db.scalars(
                select(ProcessedRecord).where(ProcessedRecord.execution_id == prev_ex.id))],
                cfg.collection, today) or None if prev_ex else None
            started = _now()
            results = run_analyses(current, cfg.analysis, execution_id=eid,
                                   config_version=ex.config_version, previous=previous,
                                   fx=fx_table(db, cfg.analysis.max_rate_age_days),
                                   ignore_words=[w for t in cfg.entity_types for w in t.ignore_words],
                                   history=_history(db, ex), extra=_tone(db, ex, cfg, current))
            watch(db, ex, ZoneInfo(cfg.collection.timezone), current, previous, results)
            for r in results:
                db.add(AnalysisResult(execution_id=eid, config_id=ex.config_id, config_version=ex.config_version,
                                      analysis_type=r.analysis_type.value, payload=r.model_dump(mode="json")))
            db.add(Task(execution_id=eid, source_name=", ".join(r.analysis_type.value for r in results),
                        task_type="analysis", status="succeeded", records=len(results),
                        started_at=started, finished_at=_now()))
            if len(current) < len(everything):
                ex.log = [*ex.log, f"{_now():%H:%M:%S} analysis: {len(everything) - len(current)} record(s) outside the "
                                   "project's countries, dates, languages or keywords were left out"]
            ex.log = [*ex.log, f"{_now():%H:%M:%S} analysis: {len(results)} module(s)"]
            db.commit()
        return execution_id
    except Cancelled:
        raise
    except Exception as e:
        _fail(eid, organisation_id, e)
        raise


# --------------------------------------------------------------------------- stage 4: reporting (M6)
@celery_app.task(name="pipeline.report")
def report(execution_id: str, organisation_id: str) -> str:
    eid = UUID(execution_id)
    try:
        with tenant_session(organisation_id) as db:
            ex = db.get(Execution, eid)
            _stage(db, ex, "reporting", "reporting started")
            project = db.get(Project, ex.project_id)
            cfg = read_settings(db.get(ProjectConfig, ex.config_id))
            result_rows = db.scalars(select(AnalysisResult).where(AnalysisResult.execution_id == eid)).all()
            results = [AnalysisResultModel(**r.payload) for r in result_rows]
            acq = db.scalars(select(Task).where(Task.execution_id == eid, Task.task_type == "acquisition")).all()
            tasks = [TaskOutcome(source_id=t.source_id or t.id, source_name=t.source_name, status=TaskStatus(t.status),
                                 connector=t.connector, records=t.records, error=t.error, notes=t.notes or [])
                     for t in acq]
            processed = [_to_processed_model(p) for p in
                         db.scalars(select(ProcessedRecord).where(ProcessedRecord.execution_id == eid))]
            storage = get_storage()
            data, fmt = render_pdf(project={"name": project.name, "objective": cfg.objective},
                                   execution={"id": str(eid), "config_version": ex.config_version,
                                              "status": _final_status(acq)},
                                   results=results,
                                   quality=QualityReport(**ex.quality) if ex.quality else None, tasks=tasks)
            for f, blob in ((fmt, data), ("csv", render_csv(processed))):
                rep = Report(execution_id=eid, format=f,
                             storage_key=storage.put(f"reports/{eid}/report.{f}", blob, "application/octet-stream"),
                             results=list(result_rows))
                db.add(rep)
            ex.status, ex.stage, ex.finished_at = _final_status(acq), "done", _now()
            ex.log = [*ex.log, f"{_now():%H:%M:%S} report ready ({fmt.upper()} + CSV); execution {ex.status}"]
            db.commit()
        return execution_id
    except Cancelled:
        raise
    except Exception as e:
        _fail(eid, organisation_id, e)
        raise


def _final_status(acq_tasks: list[Task]) -> str:
    """R-11: one failing source makes the run 'partially_completed', not 'failed'."""
    ok = [t for t in acq_tasks if t.status in ("succeeded", "partial")]
    if acq_tasks and len(ok) == len(acq_tasks) and all(t.status == "succeeded" for t in acq_tasks):
        return "completed"
    return "partially_completed" if ok else "failed"


def start_execution(execution_id: UUID, organisation_id: UUID) -> None:
    """Queue the 4 stages as one Celery chain (or run them in order in eager mode)."""
    args = (str(execution_id), str(organisation_id))
    workflow = chain(acquire.si(*args), process.si(*args),
                     analyse.si(*args), report.si(*args))
    try:
        workflow.apply_async()
    except Cancelled:
        log.info("execution %s cancelled", execution_id)
    except Exception as e:                      # eager mode surfaces errors here; already recorded by _fail
        log.warning("execution %s stopped: %s", execution_id, e)
