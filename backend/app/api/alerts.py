"""Channels, alert rules, alerts, name reviews and AI texts."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field, TypeAdapter, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from sentinelle_contracts import AlertSpec, Hit, UnsafeURLError, validate_url
from sentinelle_llm import LLMDisabled

from ..agents import start_run
from ..core.db import get_db
from ..core.security import current_user
from ..credentials import lock
from ..delivery import SendError, send
from ..llm import llm_settings
from ..matching import join
from ..models import Alert, AlertRule, Channel, MatchReview, Project, User
from ..schemas import ORM
from .agents import RunOut
from .deps import get_project

router = APIRouter(prefix="/api", tags=["alerts"])


class ChannelIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["email", "slack", "teams", "webhook"]
    target: str = Field(min_length=5, max_length=1000)
    secret: Optional[str] = Field(default=None, min_length=16, max_length=200)      # webhook: signs each message


class ChannelOut(ORM):
    id: UUID
    name: str
    kind: str
    hint: str
    enabled: bool


class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    spec: AlertSpec
    channel_ids: list[UUID] = Field(default_factory=list, max_length=20)
    enabled: bool = True
    quiet_from: Optional[int] = Field(default=None, ge=0, le=23)
    quiet_to: Optional[int] = Field(default=None, ge=0, le=23)


class RuleOut(RuleIn, ORM):
    id: UUID


class DeliveryOut(ORM):
    channel_id: Optional[UUID]
    status: str
    attempts: int
    error: Optional[str]
    next_try_at: datetime
    sent_at: Optional[datetime]


class AlertOut(ORM):
    id: UUID
    rule_id: Optional[UUID]
    execution_id: UUID
    title: str
    hits: list[Hit]
    created_at: datetime
    read_at: Optional[datetime]
    deliveries: list[DeliveryOut]


class ReviewOut(ORM):
    id: UUID
    entity_type: str
    name_a: str
    name_b: str
    score: int
    status: str
    opinion: Optional[str]
    opinion_reason: str


class ReviewIn(BaseModel):
    same: bool


class WriteIn(BaseModel):
    language: Literal["fr", "en", "ar"] = "fr"


# --------------------------------------------------------------------------- channels (shared by the organisation)
@router.get("/channels", response_model=list[ChannelOut])
def channels(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return db.scalars(select(Channel).order_by(Channel.name)).all()


@router.post("/channels", response_model=ChannelOut, status_code=201)
def add_channel(body: ChannelIn, db: Session = Depends(get_db), _: User = Depends(current_user)):
    target = body.target.strip()
    if body.kind == "email":
        try:
            target = TypeAdapter(EmailStr).validate_python(target)
        except ValidationError as e:
            raise HTTPException(422, "This is not an e-mail address.") from e
        name, _, host = target.partition("@")
        hint = f"{name[0]}…@{host}"
    else:
        try:
            validate_url(target)
        except UnsafeURLError as e:
            raise HTTPException(422, str(e)) from e
        hint = urlsplit(target).hostname or ""              # the rest of a webhook address is a password
        if body.kind == "webhook" and not body.secret:
            raise HTTPException(422, "A webhook needs a secret of 16 characters or more, to sign the messages.")
    c = Channel(name=body.name, kind=body.kind, target=lock(target), hint=hint[:120], secret=lock(body.secret) if body.secret else None)
    db.add(c)
    db.commit()
    return c


def _channel(channel_id: UUID, db: Session = Depends(get_db), _: User = Depends(current_user)) -> Channel:
    c = db.get(Channel, channel_id)
    if c is None:
        raise HTTPException(404, "Channel not found")
    return c


@router.post("/channels/{channel_id}/test", status_code=204)
def test_channel(c: Channel = Depends(_channel)):
    try:
        send(c, {"type": "test", "id": "test", "project": "Sentinelle", "title": "Test", "lines": ["This channel works."], "items": []}, "test")
    except SendError as e:
        raise HTTPException(502, str(e)) from e
    return Response(status_code=204)


@router.delete("/channels/{channel_id}", status_code=204)
def delete_channel(c: Channel = Depends(_channel), db: Session = Depends(get_db)):
    db.delete(c)
    db.commit()
    return Response(status_code=204)


# --------------------------------------------------------------------------- rules and alerts
def _rule(rule_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db)) -> AlertRule:
    r = db.get(AlertRule, rule_id)
    if r is None or r.project_id != project.id:
        raise HTTPException(404, "Rule not found")
    return r


def _values(body: RuleIn, db: Session) -> dict[str, Any]:
    known = set(db.scalars(select(Channel.id)))
    if set(body.channel_ids) - known:
        raise HTTPException(422, "A chosen channel no longer exists.")
    return {**body.model_dump(exclude={"spec", "channel_ids"}), "spec": body.spec.model_dump(mode="json"), "channel_ids": [str(c) for c in body.channel_ids]}


@router.get("/projects/{project_id}/alert-rules", response_model=list[RuleOut])
def rules(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(AlertRule).where(AlertRule.project_id == project.id).order_by(AlertRule.created_at)).all()


@router.post("/projects/{project_id}/alert-rules", response_model=RuleOut, status_code=201)
def add_rule(body: RuleIn, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    r = AlertRule(project_id=project.id, **_values(body, db))
    db.add(r)
    db.commit()
    return r


@router.put("/projects/{project_id}/alert-rules/{rule_id}", response_model=RuleOut)
def edit_rule(body: RuleIn, r: AlertRule = Depends(_rule), db: Session = Depends(get_db)):
    for k, v in _values(body, db).items():
        setattr(r, k, v)
    db.commit()
    return r


@router.delete("/projects/{project_id}/alert-rules/{rule_id}", status_code=204)
def delete_rule(r: AlertRule = Depends(_rule), db: Session = Depends(get_db)):
    db.delete(r)
    db.commit()
    return Response(status_code=204)


@router.get("/projects/{project_id}/alerts", response_model=list[AlertOut])
def alerts(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(Alert).where(Alert.project_id == project.id).order_by(Alert.created_at.desc()).limit(100)).all()


@router.post("/projects/{project_id}/alerts/read", status_code=204)
def read_alerts(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    db.execute(update(Alert).where(Alert.project_id == project.id, Alert.read_at.is_(None)).values(read_at=datetime.now(timezone.utc)))
    db.commit()
    return Response(status_code=204)


@router.get("/projects/{project_id}/alerts/unread", response_model=int)
def unread(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalar(select(func.count()).select_from(Alert).where(Alert.project_id == project.id, Alert.read_at.is_(None))) or 0


# --------------------------------------------------------------------------- names to compare
@router.get("/projects/{project_id}/match-reviews", response_model=list[ReviewOut])
def reviews(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(MatchReview).where(MatchReview.project_id == project.id, MatchReview.status == "pending").order_by(MatchReview.score.desc())).all()


@router.post("/projects/{project_id}/match-reviews/{review_id}", response_model=ReviewOut)
def decide_review(review_id: UUID, body: ReviewIn, project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.get(MatchReview, review_id, with_for_update=True)
    if r is None or r.project_id != project.id:
        raise HTTPException(404, "Review not found")
    if r.status != "pending":
        raise HTTPException(409, "This was already decided.")
    if body.same:
        join(db, r)
    r.status, r.decided_at, r.user_id = "same" if body.same else "different", datetime.now(timezone.utc), user.id
    db.commit()
    db.refresh(r)
    return r


# --------------------------------------------------------------------------- texts and opinions by AI
@router.post("/projects/{project_id}/agents/{agent}", response_model=RunOut, status_code=202)
def run_writer(agent: Literal["analyst", "report_writer", "matcher"], body: WriteIn, background: BackgroundTasks, project: Project = Depends(get_project),
               db: Session = Depends(get_db), user: User = Depends(current_user)):
    try:
        llm_settings().model_for("classify" if agent == "matcher" else "write")
    except LLMDisabled as e:
        raise HTTPException(409, str(e)) from e
    return start_run(db, background, agent, {"language": body.language}, project_id=project.id, user_id=user.id)
