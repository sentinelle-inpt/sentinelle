"""Execution pipeline (owner: M1) — the glue between the database and the data-engine stages.

    start_execution(id) -> chain( acquire -> process -> analyse -> report )

Each task: load inputs from the DB -> call ONE pure data-engine function -> save outputs.
The stages themselves (M3, M4, M5, M6) never touch the database.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import UUID

from celery import chain
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_engine.acquisition import run_acquisition
from data_engine.analytics import run_analyses
from data_engine.common.storage import get_storage
from data_engine.processing import process_records
from data_engine.reporting import render_csv, render_pdf
from sentinelle_contracts import (AnalysisResult as AnalysisResultModel, ExtractedRecord,
                                  ProcessedRecord as ProcessedModel, ProjectConfig as ConfigSettings,
                                  QualityReport, SourceSpec, SourceType, TaskOutcome, TaskStatus)

from .core.db import SessionLocal
from .core.tenancy import set_tenant
from .models import (AnalysisResult, Collection, DataRecord, DataSource, Execution, ProcessedRecord,
                     Project, ProjectConfig, Report, Task)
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
                          record_type=p.record_type, entity=p.entity, price=p.price, currency=p.currency,
                          availability=p.availability, clean_text=p.clean_text, language=p.language,
                          keywords=p.keywords or [], attributes=p.attributes or {}, source_url=p.source_url)


# --------------------------------------------------------------------------- stage 1: acquisition (M3)
@celery_app.task(name="pipeline.acquire")
def acquire(execution_id: str, organisation_id: str) -> str:
    eid = UUID(execution_id)
    try:
        with tenant_session(organisation_id) as db:
            ex = db.get(Execution, eid)
            _stage(db, ex, "acquisition", "acquisition started")
            cfg = ConfigSettings(**db.get(ProjectConfig, ex.config_id).settings)
            sources = db.scalars(select(DataSource).where(DataSource.project_id == ex.project_id,
                                                          DataSource.status == "active")).all()
            specs = [SourceSpec(source_id=s.id, name=s.name, url=s.url, source_type=SourceType(s.source_type),
                                competitor=s.competitor, extraction_schema=s.extraction_schema, wait_for=s.wait_for)
                     for s in sources]
            out = run_acquisition(specs, execution_id=ex.id, project_id=ex.project_id,
                                  config_version=ex.config_version, storage=get_storage(),
                                  objective=cfg.objective, max_items=cfg.collection.max_items_per_source)
            collections: dict[UUID, Collection] = {}
            for t in out.tasks:
                db.add(Task(execution_id=ex.id, source_id=t.source_id, source_name=t.source_name,
                            task_type="acquisition", status=t.status.value, connector=t.connector,
                            records=t.records, error=t.error, notes=t.notes,
                            started_at=t.started_at, finished_at=t.finished_at))
                col = Collection(execution_id=ex.id, source_id=t.source_id, status=t.status.value)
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
            db.commit()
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
            cfg = ConfigSettings(**db.get(ProjectConfig, ex.config_id).settings)
            rows = db.scalars(select(DataRecord).where(DataRecord.execution_id == eid)).all()
            raw = [ExtractedRecord(record_id=r.id, execution_id=eid, project_id=ex.project_id,
                                   config_version=ex.config_version, source_id=r.source_id or r.id,
                                   source_url=r.source_url, competitor=r.competitor, record_type=r.record_type,
                                   fields=r.fields, raw_storage_key=r.raw_storage_key,
                                   content_hash=r.content_hash) for r in rows]
            started = _now()
            out = process_records(raw, default_currency=cfg.analysis.currency)
            for p in out.records:
                db.add(ProcessedRecord(id=p.processed_id, execution_id=eid, raw_record_id=p.raw_record_id,
                                       source_id=p.source_id, competitor=p.competitor, record_type=p.record_type.value,
                                       entity=p.entity, price=p.price, currency=p.currency,
                                       availability=p.availability, clean_text=p.clean_text, language=p.language,
                                       keywords=p.keywords, attributes=p.attributes, source_url=p.source_url))
            ex.quality = out.quality.model_dump()
            db.add(Task(execution_id=eid, source_name="All records", task_type="processing", status="succeeded",
                        records=len(out.records), notes=out.quality.warnings, started_at=started, finished_at=_now()))
            ex.log = [*ex.log, f"{_now():%H:%M:%S} processing: {len(out.records)} records, "
                               f"{out.quality.duplicates_removed} duplicates removed"]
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
            cfg = ConfigSettings(**db.get(ProjectConfig, ex.config_id).settings)
            current = [_to_processed_model(p) for p in
                       db.scalars(select(ProcessedRecord).where(ProcessedRecord.execution_id == eid))]
            prev_ex = db.scalar(select(Execution).where(
                Execution.project_id == ex.project_id, Execution.id != eid,
                Execution.status.in_(["completed", "partially_completed"]),
                Execution.created_at < ex.created_at).order_by(Execution.created_at.desc()).limit(1))
            previous = [_to_processed_model(p) for p in db.scalars(
                select(ProcessedRecord).where(ProcessedRecord.execution_id == prev_ex.id))] if prev_ex else None
            started = _now()
            results = run_analyses(current, cfg.analysis, execution_id=eid,
                                   config_version=ex.config_version, previous=previous)
            for r in results:
                db.add(AnalysisResult(execution_id=eid, config_id=ex.config_id, config_version=ex.config_version,
                                      analysis_type=r.analysis_type.value, payload=r.model_dump(mode="json")))
            db.add(Task(execution_id=eid, source_name=", ".join(r.analysis_type.value for r in results),
                        task_type="analysis", status="succeeded", records=len(results),
                        started_at=started, finished_at=_now()))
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
            cfg = ConfigSettings(**db.get(ProjectConfig, ex.config_id).settings)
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
