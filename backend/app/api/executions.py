"""Executions (launch, monitor, cancel) and their data: records, results, reports, evidence files."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..configs import freeze_config
from ..core.config import settings
from ..core.db import get_db
from ..models import (AnalysisResult, DataRecord, Execution, Project, ProcessedRecord, Report)
from ..schemas import (AnalysisResultOut, ExecutionDetail, ExecutionOut, ProcessedPage, ProcessedRecordOut,
                       RawPage, RawRecordOut, ReportOut)
from .deps import get_execution, get_project
from .projects import validation_errors

router = APIRouter(prefix="/api", tags=["executions"])

MEDIA = {"pdf": "application/pdf", "html": "text/html; charset=utf-8", "csv": "text/csv; charset=utf-8"}


@router.post("/projects/{project_id}/executions", response_model=ExecutionOut, status_code=202)
def launch(background: BackgroundTasks, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    errors = validation_errors(db, project)                     # R-06: validate before launching
    if errors:
        raise HTTPException(422, {"message": "The project is not ready to run", "errors": errors})
    cfg = freeze_config(db, project)
    ex = Execution(project_id=project.id, config_id=cfg.id, config_version=cfg.version, status="pending")
    db.add(ex)
    project.status = "active"
    db.commit()
    from ..pipeline import start_execution                     # imported late: keeps Celery optional for tests
    if settings.celery_eager:
        background.add_task(start_execution, ex.id, ex.organisation_id)            # no Redis: run after the response is sent
    else:
        start_execution(ex.id, ex.organisation_id)                                 # enqueues the Celery chain and returns at once
    return ex


@router.get("/executions/{execution_id}", response_model=ExecutionDetail)
def detail(ex: Execution = Depends(get_execution)):
    return ex


@router.post("/executions/{execution_id}/cancel", response_model=ExecutionOut)
def cancel(ex: Execution = Depends(get_execution), db: Session = Depends(get_db)):
    if ex.status in ("pending", "running"):
        ex.status, ex.stage = "cancelled", "cancelled"
        db.commit()
    return ex


@router.get("/executions/{execution_id}/records", response_model=RawPage)
def raw_records(ex: Execution = Depends(get_execution), db: Session = Depends(get_db),
                limit: int = Query(50, le=500), offset: int = 0, source_id: UUID | None = None):
    q = select(DataRecord).where(DataRecord.execution_id == ex.id)
    if source_id:
        q = q.where(DataRecord.source_id == source_id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.order_by(DataRecord.competitor).offset(offset).limit(limit)).all()
    return RawPage(total=total, items=[RawRecordOut.model_validate(i) for i in items])


@router.get("/executions/{execution_id}/processed", response_model=ProcessedPage)
def processed_records(ex: Execution = Depends(get_execution), db: Session = Depends(get_db),
                      limit: int = Query(50, le=500), offset: int = 0, search: str | None = None):
    q = select(ProcessedRecord).where(ProcessedRecord.execution_id == ex.id)
    if search:
        q = q.where(ProcessedRecord.clean_text.ilike(f"%{search}%"))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.order_by(ProcessedRecord.entity, ProcessedRecord.competitor).offset(offset).limit(limit)).all()
    return ProcessedPage(total=total, items=[ProcessedRecordOut.model_validate(i) for i in items])


@router.get("/executions/{execution_id}/results", response_model=list[AnalysisResultOut])
def results(ex: Execution = Depends(get_execution), db: Session = Depends(get_db)):
    return db.scalars(select(AnalysisResult).where(AnalysisResult.execution_id == ex.id)).all()


@router.get("/executions/{execution_id}/reports", response_model=list[ReportOut])
def reports(ex: Execution = Depends(get_execution), db: Session = Depends(get_db)):
    return db.scalars(select(Report).where(Report.execution_id == ex.id)).all()


@router.get("/executions/{execution_id}/reports/{report_id}/download")
def download_report(report_id: UUID, ex: Execution = Depends(get_execution), db: Session = Depends(get_db)):
    from data_engine.common.storage import get_storage
    rep = db.get(Report, report_id)
    if rep is None or rep.execution_id != ex.id:
        raise HTTPException(404, "Report not found")
    name = f"sentinelle-report-{str(ex.id)[:8]}.{rep.format}"
    return Response(get_storage().get(rep.storage_key), media_type=MEDIA.get(rep.format),
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/executions/{execution_id}/evidence")
def evidence_file(key: str, ex: Execution = Depends(get_execution)):
    """Serve a stored snapshot or screenshot, only if it belongs to this execution."""
    from data_engine.common.storage import get_storage
    if not key.startswith(f"raw/{ex.id}/") or ".." in key:
        raise HTTPException(404, "File not found")
    media = "image/png" if key.endswith(".png") else "text/plain; charset=utf-8"
    try:
        return Response(get_storage().get(key), media_type=media)
    except Exception:
        raise HTTPException(404, "File not found") from None
