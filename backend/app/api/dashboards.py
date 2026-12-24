"""Dashboards, their queries, and questions about the collected data."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinelle_agents.designer import translate
from sentinelle_contracts import DashboardSpec, SemanticQuery, Widget
from sentinelle_llm import LLMDisabled, LLMError

from ..agents import start_run
from ..core.db import get_db
from ..core.security import current_user
from ..dashboards import catalogue, save_version, starter
from ..llm import gateway, llm_settings
from ..models import Dashboard, DashboardVersion, Project, User
from ..schemas import ORM
from ..semantic import MetricInfo, QueryError, Result, dimension_values, metrics_of, records_behind, run_query, settings_of
from .agents import RunOut
from .deps import get_project

router = APIRouter(prefix="/api/projects/{project_id}", tags=["dashboards"])


class DashboardOut(ORM):
    id: UUID
    title: str
    version: int
    updated_at: datetime


class DashboardDetail(DashboardOut):
    spec: DashboardSpec


class DashboardSave(BaseModel):
    spec: DashboardSpec
    base_version: int                               # the version that was edited: nobody's work is overwritten silently


class Vocabulary(BaseModel):
    metrics: list[MetricInfo]
    values: dict[str, list[str]]
    currency: str


class SourceRow(BaseModel):
    competitor: Optional[str]
    entity: str
    variant: Optional[str]
    country: Optional[str]
    observed_at: datetime
    value: float
    unit: Optional[str]
    execution_id: UUID
    raw_record_id: UUID
    source_url: str


class DataQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    language: Literal["fr", "en", "ar"] = "fr"


class DataAnswer(BaseModel):
    widget: Optional[Widget] = None
    result: Optional[Result] = None
    why_not: str = ""


def _dashboard(dashboard_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db)) -> Dashboard:
    d = db.get(Dashboard, dashboard_id)
    if d is None or d.project_id != project.id:
        raise HTTPException(404, "Dashboard not found")
    return d


def _detail(db: Session, d: Dashboard, version: int | None = None) -> dict[str, Any]:
    spec = db.scalar(select(DashboardVersion.spec).where(DashboardVersion.dashboard_id == d.id, DashboardVersion.version == (version or d.version)))
    if spec is None:
        raise HTTPException(404, "Version not found")
    return {"id": d.id, "title": d.title, "version": d.version, "updated_at": d.updated_at, "spec": spec}


@router.get("/vocabulary", response_model=Vocabulary)
def vocabulary(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    cfg = settings_of(db, project)
    return {"metrics": list(metrics_of(cfg).values()), "values": dimension_values(db, project.id), "currency": cfg.analysis.currency}


@router.post("/query", response_model=Result)
def query(q: SemanticQuery, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    try:
        return run_query(db, project, q)
    except QueryError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/query/records", response_model=list[SourceRow])
def query_records(q: SemanticQuery, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    try:
        return records_behind(db, project, q)
    except QueryError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/ask-data", response_model=DataAnswer)
def ask_data(body: DataQuestion, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    """The model writes the query, the database gives the numbers: no figure here comes from a model."""
    try:
        widget, why_not = translate(gateway(db, project.id), body.question, catalogue(db, project), body.language)
        return {"widget": widget, "why_not": why_not, "result": run_query(db, project, widget.query) if widget and widget.query else None}
    except QueryError as e:
        return {"why_not": str(e)}
    except LLMError as e:
        raise HTTPException(503 if e.retryable else 409, str(e)) from e


@router.get("/dashboards", response_model=list[DashboardOut])
def dashboards(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(Dashboard).where(Dashboard.project_id == project.id).order_by(Dashboard.created_at)).all()


@router.post("/dashboards", response_model=DashboardDetail, status_code=201)
def create(spec: Optional[DashboardSpec] = None, project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Without a body: a first dashboard made from the project's configuration."""
    d = Dashboard(project_id=project.id, title="", version=0)
    save_version(db, d, spec or starter(settings_of(db, project), project.name[:160]), user.id)
    db.commit()
    return _detail(db, d)


@router.post("/dashboards/design", response_model=RunOut, status_code=202)
def design(body: DataQuestion, background: BackgroundTasks, project: Project = Depends(get_project), db: Session = Depends(get_db),
           user: User = Depends(current_user)):
    try:
        llm_settings().model_for("plan")
    except LLMDisabled as e:
        raise HTTPException(409, str(e)) from e
    return start_run(db, background, "designer", {"request": body.question, "language": body.language}, project_id=project.id, user_id=user.id)


@router.get("/dashboards/{dashboard_id}", response_model=DashboardDetail)
def read(version: Optional[int] = None, d: Dashboard = Depends(_dashboard), db: Session = Depends(get_db)):
    return _detail(db, d, version)


@router.put("/dashboards/{dashboard_id}", response_model=DashboardDetail)
def save(body: DashboardSave, d: Dashboard = Depends(_dashboard), db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.refresh(d, with_for_update=True)
    if d.version != body.base_version:
        raise HTTPException(409, f"This dashboard was changed meanwhile (version {d.version}). Reload it, then make your changes again.")
    save_version(db, d, body.spec, user.id)
    db.commit()
    return _detail(db, d)


@router.delete("/dashboards/{dashboard_id}", status_code=204)
def delete(d: Dashboard = Depends(_dashboard), db: Session = Depends(get_db)):
    db.delete(d)
    db.commit()
    return Response(status_code=204)
