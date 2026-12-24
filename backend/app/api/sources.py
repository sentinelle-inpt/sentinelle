"""Around sources: Scout proposals, extraction rules, file imports, schedule, page changes and stored keys."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import PurePath
from typing import Literal, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from data_engine.acquisition.connectors.file_connector import read_table
from data_engine.common.storage import get_storage
from sentinelle_contracts import ScheduleSpec, UnsafeURLError, validate_url
from sentinelle_llm import LLMDisabled

from ..agents import enqueue, start_run
from ..configs import latest_config, read_settings, save_config
from ..core.db import get_db
from ..core.security import current_user
from ..credentials import lock
from ..llm import llm_settings
from ..models import AgentRun, Credential, DataSource, PageChange, Project, Schedule, SourceProposal, User
from ..scheduling import next_slot
from ..schemas import ORM, SourceOut
from ..sources import health, rules_input, rules_pending
from .agents import RunOut, get_run
from .deps import get_project

router = APIRouter(prefix="/api", tags=["sources"])
MAX_UPLOAD = 20 * 1024 * 1024


class ProposalOut(ORM):
    id: UUID
    name: str
    url: str
    source_type: str
    competitor: Optional[str]
    country: Optional[str]
    reason: str
    confidence: str
    robots: str
    reachable: bool
    note: str
    title: str
    status: str
    created_at: datetime


class ScoutIn(BaseModel):
    language: Literal["fr", "en", "ar"] = "fr"


class Decisions(BaseModel):
    approve: list[UUID] = Field(default_factory=list, max_length=200)
    reject: list[UUID] = Field(default_factory=list, max_length=200)


class DecisionIn(BaseModel):
    approved: bool


class ScheduleIn(BaseModel):
    spec: ScheduleSpec
    enabled: bool = True


class ScheduleOut(ORM):
    spec: ScheduleSpec
    timezone: str
    enabled: bool
    next_run_at: Optional[datetime]
    last_run_at: Optional[datetime]
    last_result: str


class ChangeOut(ORM):
    id: UUID
    source_id: UUID
    execution_id: UUID
    kind: str
    detail: str
    visual_change: Optional[float]
    resolved: bool
    created_at: datetime


class HealthOut(BaseModel):
    source_id: UUID
    score: Optional[int]
    last_success: Optional[datetime]
    drifted: bool
    rules_run: Optional[UUID] = None              # rules being written, or waiting for approval


class CredentialIn(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
    host: str = Field(pattern=r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?$")
    secret: str = Field(min_length=4, max_length=4000, repr=False)


class CredentialOut(ORM):
    id: UUID
    name: str
    host: str
    created_at: datetime


def _ai(task: Literal["extract"]) -> None:
    try:
        llm_settings().model_for(task)
    except LLMDisabled as e:
        raise HTTPException(409, str(e)) from e


def _source(db: Session, project: Project, source_id: UUID) -> DataSource:
    src = db.get(DataSource, source_id)
    if src is None or src.project_id != project.id:
        raise HTTPException(404, "Source not found")
    return src


# ---- Scout
@router.post("/projects/{project_id}/scout", response_model=RunOut, status_code=202)
def scout(body: ScoutIn, background: BackgroundTasks, project: Project = Depends(get_project), db: Session = Depends(get_db),
          user: User = Depends(current_user)):
    _ai("extract")
    row = latest_config(db, project)
    if row is None or not read_settings(row).objective.strip():
        raise HTTPException(422, "Define the project's objective first.")
    cfg = read_settings(row)
    known = [*db.scalars(select(DataSource.url).where(DataSource.project_id == project.id)),
             *db.scalars(select(SourceProposal.url).where(SourceProposal.project_id == project.id))]
    return start_run(db, background, "scout", {
        "objective": cfg.objective, "language": body.language, "countries": cfg.collection.countries, "keywords": cfg.collection.keywords,
        "competitors": [c.name + (f" ({c.website})" if c.website else "") for c in cfg.competitors], "known_urls": known},
        project_id=project.id, user_id=user.id)


@router.get("/projects/{project_id}/proposals", response_model=list[ProposalOut])
def proposals(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(SourceProposal).where(SourceProposal.project_id == project.id)
                      .order_by(SourceProposal.created_at.desc(), SourceProposal.name)).all()


@router.post("/projects/{project_id}/proposals/decide", response_model=list[SourceOut])
def decide_proposals(body: Decisions, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    """The only way from a proposal to a source."""
    rows = {p.id: p for p in db.scalars(select(SourceProposal).where(
        SourceProposal.project_id == project.id, SourceProposal.status == "proposed").with_for_update())}
    if set(body.approve) & set(body.reject) or not {*body.approve, *body.reject} <= set(rows):
        raise HTTPException(409, "A proposal was already decided, or does not exist.")
    created = []
    for pid in body.approve:
        p = rows[pid]
        if p.robots != "allowed":
            raise HTTPException(422, f"{p.name}: this address may not be collected ({p.note or p.robots}).")
        try:
            validate_url(p.url)
        except UnsafeURLError as e:
            raise HTTPException(422, f"{p.name}: {e}") from e
        source = DataSource(project_id=project.id, name=p.name, url=p.url, source_type=p.source_type, competitor=p.competitor, country=p.country)
        db.add(source)
        db.flush()
        p.status, p.source_id = "approved", source.id
        created.append(source)
    for pid in body.reject:
        rows[pid].status = "rejected"
    db.commit()
    return created


# ---- extraction rules
@router.post("/projects/{project_id}/sources/{source_id}/rules", response_model=RunOut, status_code=202)
def write_rules(source_id: UUID, background: BackgroundTasks, project: Project = Depends(get_project), db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    source = _source(db, project, source_id)
    if source.source_type not in ("static_page", "dynamic_page"):
        raise HTTPException(422, "Only web pages need extraction rules.")
    _ai("extract")
    if run := rules_pending(db, source.id):
        return run
    return start_run(db, background, "extractor", rules_input(db, project, source), project_id=project.id, user_id=user.id)


@router.post("/agent-runs/{run_id}/decision", response_model=RunOut)
def decide_run(body: DecisionIn, background: BackgroundTasks, run: AgentRun = Depends(get_run), db: Session = Depends(get_db)):
    """Answer an agent that waits. Only the first answer counts."""
    taken = db.execute(update(AgentRun).where(AgentRun.id == run.id, AgentRun.status == "waiting").values(status="pending")
                       .execution_options(synchronize_session=False))
    db.commit()
    if taken.rowcount != 1:
        raise HTTPException(409, "This agent is not waiting for an answer.")
    db.refresh(run)
    enqueue(background, run, body.model_dump())
    return run


# ---- imports
@router.post("/projects/{project_id}/imports", response_model=SourceOut, status_code=201)
def import_file(file: UploadFile = File(...), competitor: str = Form("", max_length=120), project: Project = Depends(get_project),
                db: Session = Depends(get_db)):
    name = PurePath((file.filename or "import.csv").replace("\\", "/")).name[:120]
    ext = PurePath(name).suffix.lower()
    if ext not in (".csv", ".xlsx"):
        raise HTTPException(422, "Send a .csv or .xlsx file.")
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 20 MB.")
    try:
        rows = read_table(data, name)
    except ValueError as e:
        raise HTTPException(422, f"{name}: {e}") from e
    row = latest_config(db, project)
    if row is None:
        raise HTTPException(422, "The project has no configuration.")
    entity = read_settings(row).entity_types[0]
    accepted = next(({a.key, *a.fields} for a in entity.attributes if a.key == entity.name_from), {entity.name_from})
    if not rows or not accepted & set(rows[0]):
        raise HTTPException(422, f"{name}: a column named {' or '.join(sorted(accepted))} is needed, with at least one row.")
    key = get_storage().put(f"imports/{project.id}/{uuid4()}{ext}", data)
    src = DataSource(project_id=project.id, name=name, url=key, source_type="file", competitor=competitor or None, entity_type=entity.key)
    db.add(src)
    db.commit()
    return src


# ---- health and changes
@router.get("/projects/{project_id}/sources/health", response_model=list[HealthOut])
def sources_health(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    open_drift = set(db.scalars(select(PageChange.source_id).where(
        PageChange.project_id == project.id, PageChange.kind == "drift", PageChange.resolved.is_(False))))
    out = []
    for s in project.sources:
        score, last = health(db, s)
        run = rules_pending(db, s.id)
        out.append(HealthOut(source_id=s.id, score=score, last_success=last, drifted=s.id in open_drift, rules_run=run.id if run else None))
    return out


@router.get("/projects/{project_id}/changes", response_model=list[ChangeOut])
def changes(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(PageChange).where(PageChange.project_id == project.id).order_by(PageChange.created_at.desc()).limit(100)).all()


# ---- schedule
@router.get("/projects/{project_id}/schedule", response_model=Optional[ScheduleOut])
def read_schedule(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    row = db.scalar(select(Schedule).where(Schedule.project_id == project.id))
    if row:
        return row
    cfg = latest_config(db, project)
    planned = read_settings(cfg) if cfg else None               # proposed in the plan, not switched on yet
    if planned is None or planned.schedule is None:
        return None
    return ScheduleOut(spec=planned.schedule, timezone=planned.collection.timezone, enabled=False, next_run_at=None, last_run_at=None, last_result="")


@router.put("/projects/{project_id}/schedule", response_model=ScheduleOut)
def put_schedule(body: ScheduleIn, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    cfg = latest_config(db, project)
    if cfg is None:
        raise HTTPException(422, "The project has no configuration.")
    current = read_settings(cfg)
    save_config(db, project, current.model_copy(update={"schedule": body.spec}))
    row = db.scalar(select(Schedule).where(Schedule.project_id == project.id)) or Schedule(project_id=project.id, last_result="")
    row.spec, row.timezone, row.enabled = body.spec.model_dump(mode="json"), current.collection.timezone, body.enabled
    row.next_run_at = next_slot(body.spec, row.timezone, datetime.now(timezone.utc)) if body.enabled else None
    db.add(row)
    db.commit()
    return row


# ---- keys
@router.get("/credentials", response_model=list[CredentialOut])
def list_credentials(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return db.scalars(select(Credential).order_by(Credential.name)).all()


@router.post("/credentials", response_model=CredentialOut, status_code=201)
def add_credential(body: CredentialIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    if db.scalar(select(Credential).where(Credential.name == body.name)):
        raise HTTPException(409, "A key with this name exists. Delete it first.")
    row = Credential(name=body.name, host=body.host.lower(), secret=lock(body.secret))
    db.add(row)
    db.commit()
    return row


@router.delete("/credentials/{credential_id}", status_code=204)
def delete_credential(credential_id: UUID, db: Session = Depends(get_db), _: User = Depends(current_user)):
    row = db.get(Credential, credential_id)
    if row is None:
        raise HTTPException(404, "Key not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)
