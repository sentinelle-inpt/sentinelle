"""What happens around sources: noticing changes, asking for new extraction rules, and rating reliability."""
from __future__ import annotations

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_engine.acquisition.extraction import Profile, drift, visual_change
from data_engine.common.storage import get_storage
from sentinelle_contracts import SourceSpec, SourceType
from sentinelle_llm import LLMDisabled

from .llm import llm_settings
from .models import AgentRun, Collection, DataSource, Execution, PageChange, Project, Task

log = logging.getLogger("sentinelle.sources")
PAGES = (SourceType.STATIC_PAGE, SourceType.DYNAMIC_PAGE)


def note_changes(db: Session, ex: Execution, collections: dict[UUID, Collection], specs: dict[UUID, SourceSpec]) -> list[UUID]:
    """Compare each source with its last good run. Returns the pages that no longer fit their rules."""
    drifted: list[UUID] = []
    for source_id, now in collections.items():
        spec = specs[source_id]
        if now.profile is None:
            continue
        if spec.source_type == SourceType.FILE:                    # a file is read once, or its history would be counted twice
            source = db.get(DataSource, source_id)
            if source and now.status == "succeeded" or source and now.profile["items"]:
                source.status = "imported"
            continue
        rows = db.execute(select(Collection, Execution).join(Execution, Execution.id == Collection.execution_id)
                          .where(Collection.source_id == source_id, Collection.execution_id != ex.id, Collection.profile.is_not(None))
                          .order_by(Execution.created_at.desc()).limit(20)).all()
        before = next((c for c, _ in rows if c.profile and c.profile["items"]), None)
        if before is None or before.profile is None:
            continue
        why = drift(Profile(**before.profile), Profile(**now.profile)) if spec.source_type in PAGES else None
        if not why and before.profile["content_hash"] == now.profile["content_hash"]:
            continue
        looks = None
        if before.screenshot_key and now.screenshot_key:
            try:
                looks = visual_change(get_storage().get(before.screenshot_key), get_storage().get(now.screenshot_key))
            except Exception:
                log.info("screenshots of source %s could not be compared", source_id)
        db.add(PageChange(project_id=ex.project_id, source_id=source_id, execution_id=ex.id, kind="drift" if why else "content",
                          detail=why or f"{before.profile['items']} item(s) before, {now.profile['items']} now", visual_change=looks))
        if why:
            drifted.append(source_id)
            ex.log = [*(ex.log or []), f"[changes] {spec.name}: the page layout seems to have changed: {why}"]
    return drifted


def rules_input(db: Session, project: Project, source: DataSource) -> dict[str, object]:
    from .configs import latest_config, read_settings
    cfg = latest_config(db, project)
    if cfg is None:
        raise ValueError("the project has no configuration")
    types = read_settings(cfg).entity_types
    entity = next((t for t in types if t.key == source.entity_type), types[0])
    return {"source_id": str(source.id), "name_from": entity.name_from,
            "attributes": [{"name": a.key, "label": a.label, "type": a.type, "required": a.key == entity.name_from} for a in entity.attributes]}


def propose_new_rules(db: Session, project_id: UUID, drifted: list[UUID]) -> None:
    """Ask the rule writer for a replacement, which then waits for a person. Never fails a collection."""
    if not drifted:
        return
    try:
        llm_settings().model_for("extract")
    except LLMDisabled:
        return
    from .agents import enqueue
    for source_id in drifted:
        try:
            project, source = db.get(Project, project_id), db.get(DataSource, source_id)
            if project is None or source is None or rules_pending(db, source_id):
                continue
            data = rules_input(db, project, source)
            run = AgentRun(agent="extractor", input=data, state=data, project_id=project_id)
            db.add(run)
            db.commit()
            enqueue(None, run)
        except Exception:
            log.exception("no new rules could be requested for source %s", source_id)
            db.rollback()


def rules_pending(db: Session, source_id: UUID) -> AgentRun | None:
    runs = db.scalars(select(AgentRun).where(AgentRun.agent == "extractor", AgentRun.status.in_(["pending", "running", "waiting"])))
    return next((r for r in runs if r.input.get("source_id") == str(source_id)), None)


def health(db: Session, source: DataSource) -> tuple[int | None, datetime | None]:
    """0..100 over the last ten runs, recent runs counting more, and the last success. None: never run."""
    tasks = db.scalars(select(Task).join(Execution, Execution.id == Task.execution_id)
                       .where(Task.source_id == source.id, Task.task_type == "acquisition")
                       .order_by(Execution.created_at.desc()).limit(10)).all()
    if not tasks:
        return None, None
    worth = {"succeeded": 1.0, "partial": 0.6}
    weights = [0.8 ** i for i in range(len(tasks))]
    score = sum(w * (worth.get(t.status, 0.0) if t.records else 0.0) for w, t in zip(weights, tasks, strict=True)) / sum(weights)
    return round(score * 100), next((t.finished_at for t in tasks if t.records and t.status in worth), None)
