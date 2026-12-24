"""Internal documents: reading, searching and answering with citations. Everything stays inside one organisation."""
from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timezone
from math import log as ln
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from data_engine.common.storage import get_storage
from data_engine.documents import DocumentError, parse, redact, split, words
from sentinelle_llm import LLMDisabled, LLMError, LLMRequest, Passage, load_prompt
from sentinelle_llm.grounding import Grounded, ground
from sentinelle_llm.providers.embeddings import get_embedder

from .core.db import SessionLocal
from .llm import gateway, llm_settings
from .models import Document, DocumentChunk
from .pipeline import tenant_session
from .worker import celery_app

log = logging.getLogger("sentinelle.documents")
POOL, TOP = 30, 8


def embed(texts: list[str], kind: str) -> tuple[list[list[float]], str] | None:
    """(vectors, model name), or None when no embedding model is configured."""
    s = llm_settings()
    if not s.embeddings:
        return None
    return get_embedder(s).embed(texts, "query" if kind == "query" else "document"), s.embeddings


@celery_app.task(name="documents.ingest")  # type: ignore[untyped-decorator]
def ingest(document_id: str, organisation_id: str) -> None:
    with tenant_session(organisation_id) as db:
        doc = db.get(Document, UUID(document_id))
        if doc is None:
            return
        doc.status, doc.error = "reading", None
        db.commit()
        try:
            parsed = parse(get_storage().get(doc.storage_key), doc.name)
            warnings, found, chunks = list(parsed.warnings), Counter[str](), []
            for c in split(parsed.pages):
                clean, personal = redact(c.text)
                found.update(personal)
                chunks.append((c, clean if doc.redact else c.text))
            vectors: list[list[float]] | None = None
            model = None
            try:
                if (done := embed([t for _, t in chunks], "document")) is not None:
                    vectors, model = done
            except LLMError as e:                      # the document stays usable: words can still be searched
                warnings.append(f"Search by meaning is not available for this document: {e}")
            db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
            for i, (c, body) in enumerate(chunks):
                db.add(DocumentChunk(document_id=doc.id, project_id=doc.project_id, position=i, page=c.page, label=c.label[:120], text=body,
                                     words=" ".join(words(f"{doc.name} {c.label} {body}")), embedding=vectors[i] if vectors else None,
                                     embedding_model=model))
            doc.status, doc.pages, doc.unit = "ready", max(p.number for p in parsed.pages), parsed.unit
            doc.personal_data, doc.warnings = dict(found), warnings
        except DocumentError as e:
            doc.status, doc.error = "failed", str(e)
        except Exception as e:
            log.exception("document %s could not be read", document_id)
            db.rollback()
            doc.status, doc.error = "failed", f"Unexpected problem ({type(e).__name__}). Details are in the server log."
        db.commit()


# --------------------------------------------------------------------------- search
def _by_words(db: Session, project_id: UUID, terms: list[str]) -> list[DocumentChunk]:
    if not terms:
        return []
    mine = select(DocumentChunk).where(DocumentChunk.project_id == project_id)
    if db.get_bind().dialect.name == "postgresql":
        vector = func.to_tsvector("simple", DocumentChunk.words)
        query = func.to_tsquery("simple", " | ".join(f"'{t}'" for t in dict.fromkeys(terms)))     # terms hold \\w characters only
        return list(db.scalars(mine.where(vector.op("@@")(query)).order_by(func.ts_rank(vector, query, 1).desc()).limit(POOL)))
    rows = [(c, Counter(c.words.split())) for c in db.scalars(mine)]
    weight = {t: ln(1 + len(rows) / (1 + sum(1 for _, w in rows if t in w))) for t in terms}
    scored = [(sum(weight[t] * w[t] / (w[t] + 1) for t in weight), c) for c, w in rows]
    return [c for s, c in sorted(scored, key=lambda x: -x[0]) if s > 0][:POOL]


def _by_meaning(db: Session, project_id: UUID, question: str) -> list[DocumentChunk]:
    try:
        done = embed([question], "query")
    except LLMError as e:
        log.warning("search by meaning skipped: %s", e)
        return []
    if done is None:
        return []
    (query,), model = done
    mine = select(DocumentChunk).where(DocumentChunk.project_id == project_id, DocumentChunk.embedding_model == model)
    if db.get_bind().dialect.name == "postgresql":
        return list(db.scalars(mine.order_by(DocumentChunk.embedding.op("<=>")(query)).limit(POOL)))

    def distance(c: DocumentChunk) -> float:
        v = c.embedding or []
        size = (sum(x * x for x in v) * sum(x * x for x in query)) ** 0.5
        return 1 - sum(a * b for a, b in zip(v, query, strict=True)) / size if size else 1.0
    return sorted(db.scalars(mine), key=distance)[:POOL]


def search(db: Session, project_id: UUID, question: str, top: int = TOP) -> list[DocumentChunk]:
    """Both rankings merged by position (reciprocal rank fusion): their scores cannot be compared directly."""
    score: Counter[UUID] = Counter()
    chunks: dict[UUID, DocumentChunk] = {}
    for ranking in (_by_words(db, project_id, words(question)), _by_meaning(db, project_id, question)):
        for i, c in enumerate(ranking):
            chunks[c.id] = c
            score[c.id] += 1 / (60 + i)  # type: ignore[assignment]
    return [chunks[i] for i, _ in score.most_common(top)]


def answer(db: Session, project_id: UUID, question: str, language: str, earlier: list[str]) -> tuple[Grounded | None, list[DocumentChunk]]:
    """None instead of an answer when the AI is off: the best passages are still useful."""
    context = f"{earlier[-1]} {question}" if earlier and len(words(question)) < 5 else question      # "and in France?"
    found = search(db, project_id, context)
    if not found:
        return Grounded(()), []
    names = {d.id: d.name for d in db.scalars(select(Document).where(Document.id.in_({c.document_id for c in found})))}
    passages = [Passage(str(c.id), c.text, f"{names[c.document_id]}, {c.label or c.page}") for c in found]
    prompt = load_prompt("answer")
    asked = "".join(f"Earlier question: {q}\n" for q in earlier[-3:]) + f"Question: {question}"
    try:
        segments = gateway(db, project_id).cited("chat", LLMRequest(
            prompt.render(language={"fr": "French", "ar": "Arabic"}.get(language, "English")), asked, max_tokens=4_000, effort="low",
            prompt_version=prompt.id), passages)
    except LLMDisabled:
        return None, found
    return ground(segments, passages), found


# --------------------------------------------------------------------------- deletion
def remove(db: Session, doc: Document) -> None:
    """The file goes first: a row without a file is visible, a file without a row would be forgotten."""
    get_storage().delete(doc.storage_key)
    db.delete(doc)


def purge(db: Session, now: datetime | None = None) -> int:
    expired = db.scalars(select(Document).where(Document.expires_at <= (now or datetime.now(timezone.utc)))).all()
    for doc in expired:
        remove(db, doc)
        db.commit()
    return len(expired)


@celery_app.task(name="documents.purge")  # type: ignore[untyped-decorator]
def purge_all() -> int:
    """Hourly. Like the scheduler, it learns which organisations have work to do and nothing else."""
    now, count = datetime.now(timezone.utc), 0
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            orgs = [str(r[0]) for r in db.execute(text("SELECT organisations_with_expired_documents(:now)"), {"now": now})]
        else:
            orgs = [str(UUID(str(r[0]))) for r in db.execute(text("SELECT DISTINCT organisation_id FROM documents WHERE expires_at <= :now"),
                                                             {"now": now.replace(tzinfo=None).isoformat(" ")})]
    for org in orgs:
        try:
            with tenant_session(org) as db:
                count += purge(db, now)
        except Exception:
            log.exception("expired documents of organisation %s could not be deleted", org)
    return count
