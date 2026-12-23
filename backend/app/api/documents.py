"""Internal documents and questions about them."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import PurePath
from typing import Any, Literal, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_engine.common.storage import get_storage
from data_engine.documents.parsing import READERS
from sentinelle_llm import LLMError

from ..core.config import settings
from ..core.db import get_db
from ..core.security import current_user
from ..documents import answer, ingest, remove
from ..models import Conversation, Document, Message, Project, User
from ..schemas import ORM
from .deps import get_project

router = APIRouter(prefix="/api/projects/{project_id}", tags=["documents"])
MAX_UPLOAD = 50 * 1024 * 1024


class DocumentOut(ORM):
    id: UUID
    name: str
    size: int
    status: str
    error: Optional[str]
    pages: int
    unit: str
    redact: bool
    personal_data: dict[str, int]
    warnings: list[str]
    created_at: datetime
    expires_at: Optional[datetime]


class Citation(BaseModel):
    id: str
    document_id: UUID
    document: str
    page: int
    unit: str
    label: str
    text: str


class SegmentOut(BaseModel):
    text: str
    cites: list[str]


class MessageOut(ORM):
    id: UUID
    question: str
    outcome: str
    segments: list[SegmentOut]
    citations: list[Citation]
    dropped: int
    created_at: datetime


class ConversationOut(ORM):
    id: UUID
    title: str
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    language: Literal["fr", "en", "ar"] = "fr"
    conversation_id: Optional[UUID] = None


def _document(document_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db)) -> Document:
    doc = db.get(Document, document_id)
    if doc is None or doc.project_id != project.id:
        raise HTTPException(404, "Document not found")
    return doc


def _conversation(db: Session, conversation_id: UUID, project: Project, user: User) -> Conversation:
    c = db.get(Conversation, conversation_id)
    if c is None or c.project_id != project.id or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return c


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(Document).where(Document.project_id == project.id).order_by(Document.created_at.desc())).all()


@router.post("/documents", response_model=DocumentOut, status_code=202)
def upload(background: BackgroundTasks, file: UploadFile = File(...), redact: bool = Form(False), keep_days: Optional[int] = Form(None, ge=1, le=3650),
           project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    name = PurePath((file.filename or "document").replace("\\", "/")).name[-200:]
    ext = PurePath(name).suffix.lower()
    if ext not in READERS:
        raise HTTPException(422, f"Supported files: {', '.join(sorted(READERS))}")
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The file is larger than 50 MB.")
    doc = Document(id=uuid4(), project_id=project.id, user_id=user.id, name=name, size=len(data), redact=redact, storage_key="",
                   expires_at=datetime.now(timezone.utc) + timedelta(days=keep_days) if keep_days else None)
    doc.storage_key = get_storage().put(f"documents/{project.organisation_id}/{project.id}/{doc.id}{ext}", data)
    db.add(doc)
    db.commit()
    args = (str(doc.id), str(doc.organisation_id))
    if settings.celery_eager:
        background.add_task(ingest, *args)
    else:
        ingest.delay(*args)
    return doc


@router.get("/documents/{document_id}/file")
def document_file(doc: Document = Depends(_document)):
    """Only PDF is shown by the browser. The rest is downloaded: an uploaded HTML page must not run here."""
    pdf = doc.name.lower().endswith(".pdf")
    return Response(get_storage().get(doc.storage_key), media_type="application/pdf" if pdf else "application/octet-stream",
                    headers={"Content-Disposition": "inline" if pdf else "attachment", "X-Content-Type-Options": "nosniff"})


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(doc: Document = Depends(_document), db: Session = Depends(get_db)):
    remove(db, doc)
    db.commit()
    return Response(status_code=204)


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.scalars(select(Conversation).where(Conversation.project_id == project.id, Conversation.user_id == user.id)
                      .order_by(Conversation.created_at.desc()).limit(50)).all()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def conversation(conversation_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _conversation(db, conversation_id, project, user)


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(_conversation(db, conversation_id, project, user))
    db.commit()
    return Response(status_code=204)


@router.post("/ask", response_model=ConversationDetail)
def ask(body: QuestionIn, project: Project = Depends(get_project), db: Session = Depends(get_db), user: User = Depends(current_user)):
    talk = _conversation(db, body.conversation_id, project, user) if body.conversation_id else None
    try:
        out, found = answer(db, project.id, body.question, body.language, [m.question for m in talk.messages] if talk else [])
    except LLMError as e:
        raise HTTPException(503 if e.retryable else 409, str(e)) from e
    docs = {d.id: d for d in db.scalars(select(Document).where(Document.id.in_({c.document_id for c in found})))}
    used = {i for s in out.segments for i in s.cites} if out else {str(c.id) for c in found}
    citations: list[dict[str, Any]] = [
        {"id": str(c.id), "document_id": str(c.document_id), "document": docs[c.document_id].name, "page": c.page, "unit": docs[c.document_id].unit,
         "label": c.label, "text": c.text} for c in found if str(c.id) in used]
    if talk is None:
        talk = Conversation(project_id=project.id, user_id=user.id, title=body.question[:200])
        db.add(talk)
        db.flush()
    talk.messages.append(Message(question=body.question, outcome="passages" if out is None else "answered" if out.found else "not_found",
                                 segments=[{"text": s.text, "cites": list(s.cites)} for s in out.segments] if out else [],
                                 citations=citations, dropped=out.dropped if out else 0))
    db.commit()
    return talk
