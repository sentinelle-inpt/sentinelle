"""Agent runs, the objective wizard and LLM usage."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sentinelle_agents import AGENTS
from sentinelle_contracts import PlanItem, UnsafeURLError, compile_plan, validate_url
from sentinelle_llm import LLMDisabled

from ..agents import start_run
from ..configs import save_config
from ..core.db import get_db
from ..core.security import current_user
from ..llm import llm_settings, month_start
from ..models import AgentRun, DataSource, LlmCall, PlanSuggestion, Project, User
from ..schemas import ORM, ProjectOut
from .deps import workspace_ids

router = APIRouter(prefix="/api", tags=["agents"])


class StepOut(ORM):
    position: int
    kind: str
    name: str
    detail: dict[str, Any]
    created_at: datetime


class RunOut(ORM):
    id: UUID
    project_id: Optional[UUID]
    agent: str
    status: str
    error: Optional[str]
    result: Optional[dict[str, Any]]
    input_tokens: int
    output_tokens: int
    cost_usd: float
    created_at: datetime
    finished_at: Optional[datetime]


class RunDetail(RunOut):
    steps: list[StepOut]
    question: Optional[dict[str, Any]] = None


class SuggestionOut(ORM):
    id: UUID
    kind: str
    proposed: PlanItem
    reason: str
    confidence: str
    status: str


class PlanOut(BaseModel):
    run: RunDetail
    objective: str
    name: str = ""
    industry: str = ""
    warnings: list[str] = Field(default_factory=list)
    suggestions: list[SuggestionOut] = Field(default_factory=list)


class ObjectiveIn(BaseModel):
    objective: str = Field(min_length=10, max_length=4000)
    language: Literal["fr", "en", "ar"] = "fr"


class ReviewedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suggestion_id: Optional[UUID] = None          # none: the user added this line
    item: PlanItem


class AcceptIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(default="", max_length=120)
    items: list[ReviewedItem]


class LlmStatus(BaseModel):
    enabled: bool
    models: dict[str, str]
    spent_usd: float
    budget_usd: float
    embeddings: str


class AgentOut(BaseModel):
    name: str
    purpose: str
    tools: list[str]
    permissions: list[str]
    max_seconds: int
    max_tokens: int


def get_run(run_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)) -> AgentRun:
    run = db.get(AgentRun, run_id)
    project = db.get(Project, run.project_id) if run and run.project_id else None
    if run is None or (project is None and run.user_id != user.id) or (
            project is not None and project.workspace_id not in workspace_ids(db, user)):
        raise HTTPException(404, "Run not found")
    return run


def _detail(run: AgentRun) -> RunDetail:
    out = RunDetail.model_validate(run)
    out.question = run.state.get("_ask") if run.status == "waiting" else None
    return out


@router.get("/agents", response_model=list[AgentOut])
def list_agents(_: User = Depends(current_user)):
    return [AgentOut(name=a.name, purpose=a.purpose, tools=list(a.tools), permissions=list(a.permissions),
                     max_seconds=a.budget.seconds, max_tokens=a.budget.tokens) for a in AGENTS.values()]


@router.get("/agent-runs", response_model=list[RunOut])
def list_runs(project_id: UUID | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    mine = select(Project.id).where(Project.workspace_id.in_(workspace_ids(db, user)))
    q = select(AgentRun).where(AgentRun.project_id.in_(mine) | ((AgentRun.project_id.is_(None)) & (AgentRun.user_id == user.id)))
    if project_id:
        q = q.where(AgentRun.project_id == project_id)
    return db.scalars(q.order_by(AgentRun.created_at.desc()).limit(100)).all()


@router.get("/agent-runs/{run_id}", response_model=RunDetail)
def read_run(run: AgentRun = Depends(get_run)):
    return _detail(run)


@router.post("/plans", response_model=RunOut, status_code=202)
def create_plan(body: ObjectiveIn, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user)):
    try:
        llm_settings().model_for("plan")
    except LLMDisabled as e:
        raise HTTPException(409, str(e)) from e
    return start_run(db, background, "planner", body.model_dump(), user_id=user.id)


def _plan_run(run: AgentRun = Depends(get_run)) -> AgentRun:
    if run.agent != "planner":
        raise HTTPException(404, "Plan not found")
    return run


@router.get("/plans/{run_id}", response_model=PlanOut)
def read_plan(run: AgentRun = Depends(_plan_run), db: Session = Depends(get_db)):
    rows = db.scalars(select(PlanSuggestion).where(PlanSuggestion.run_id == run.id).order_by(PlanSuggestion.position)).all()
    return PlanOut(run=_detail(run), objective=run.input["objective"], suggestions=rows, **(run.result or {}))


@router.post("/plans/{run_id}/project", response_model=ProjectOut, status_code=201)
def accept_plan(body: AcceptIn, run: AgentRun = Depends(_plan_run), db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """The reviewed plan becomes a project with configuration version 1."""
    db.refresh(run, with_for_update=True)                  # two clicks must not make two projects
    if run.status != "done" or run.project_id:
        raise HTTPException(409, "This plan is not ready, or already became a project.")
    try:
        config, sources = compile_plan(run.input["objective"], [r.item for r in body.items])
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    for s in sources:
        try:
            validate_url(s.url)
        except UnsafeURLError as e:
            raise HTTPException(422, f"{s.name}: {e}") from e
    project = Project(workspace_id=workspace_ids(db, user)[0], name=body.name, industry=body.industry, description="")
    db.add(project)
    db.flush()
    save_config(db, project, config)
    for s in sources:
        db.add(DataSource(project_id=project.id, name=s.name, url=s.url, source_type=s.source_type.value,
                          competitor=s.competitor, country=s.country))
    kept = {r.suggestion_id: r.item.model_dump(mode="json") for r in body.items if r.suggestion_id}
    known = db.scalars(select(PlanSuggestion).where(PlanSuggestion.run_id == run.id)).all()
    for row in known:
        row.final = kept.get(row.id)
        row.status = "rejected" if row.final is None else "accepted" if row.final == row.proposed else "edited"
    for r in body.items:
        if r.suggestion_id is None:
            data = r.item.model_dump(mode="json")
            db.add(PlanSuggestion(run_id=run.id, position=len(known), kind=r.item.kind, proposed=data, final=data,
                                  reason="", status="added"))
    run.project_id = project.id
    db.commit()
    return project


@router.get("/llm/status", response_model=LlmStatus)
def llm_status(db: Session = Depends(get_db), _: User = Depends(current_user)):
    s, models = llm_settings(), {}
    for task in ("plan", "extract", "analyse", "write", "chat", "classify"):
        try:
            models[task] = "/".join(s.model_for(task))
        except LLMDisabled:
            pass
    spent = db.scalar(select(func.coalesce(func.sum(LlmCall.cost_usd), 0.0)).where(LlmCall.created_at >= month_start()))
    return LlmStatus(enabled=s.enabled, models=models, spent_usd=spent or 0, budget_usd=s.monthly_budget_usd, embeddings=s.embeddings)
