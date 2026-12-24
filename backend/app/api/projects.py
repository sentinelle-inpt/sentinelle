"""Projects, versioned configuration, sources and validation."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from sentinelle_contracts import ProjectConfig as ConfigSettings
from sentinelle_contracts import ProjectTemplate, SourceType, UnsafeURLError, load_templates, validate_url

from ..configs import latest_config, read_settings, save_config
from ..core.config import settings as app_settings
from ..core.db import get_db
from ..core.security import current_user
from ..models import DataSource, Execution, Project, ProjectConfig, User
from ..schemas import (ConfigOut, ExecutionOut, OverviewOut, ProjectIn, ProjectOut, ProjectPatch,
                       SourceIn, SourceOut, ValidationOut)
from .deps import get_project, workspace_ids

router = APIRouter(prefix="/api", tags=["projects"])


@router.get("/templates", response_model=list[ProjectTemplate])
def list_templates(_: User = Depends(current_user)):
    """Ready-made configurations. The address of the demo pages is filled in."""
    site = app_settings.demo_site_url.rstrip("/")
    return [t.model_copy(update={"sources": [s.model_copy(update={"url": s.url.replace("{demo_site}", site)})
                                             for s in t.sources]}) for t in load_templates().values()]


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.scalars(select(Project).where(Project.workspace_id.in_(workspace_ids(db, user)))
                      .order_by(Project.updated_at.desc())).all()


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = Project(workspace_id=workspace_ids(db, user)[0], name=body.name, description=body.description,
                      industry=body.industry, status=body.status)
    db.add(project)
    db.flush()
    save_config(db, project, body.config or ConfigSettings())
    db.commit()
    return project


@router.get("/projects/{project_id}", response_model=ProjectOut)
def read_project(project: Project = Depends(get_project)):
    return project


@router.patch("/projects/{project_id}", response_model=ProjectOut)
def update_project(body: ProjectPatch, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(project, k, v)
    db.commit()
    return project


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    # Runs first: each one points to the configuration version it used, which the database refuses to drop before it.
    db.execute(delete(Execution).where(Execution.project_id == project.id))
    db.delete(project)
    db.commit()
    return Response(status_code=204)


@router.get("/projects/{project_id}/overview", response_model=OverviewOut)
def overview(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    cfg = latest_config(db, project)
    latest = db.scalar(select(Execution).where(Execution.project_id == project.id)
                       .order_by(Execution.created_at.desc()).limit(1))
    return OverviewOut(
        project=project, config_version=cfg.version if cfg else None,
        sources=db.scalar(select(func.count()).select_from(DataSource).where(DataSource.project_id == project.id)),
        executions=db.scalar(select(func.count()).select_from(Execution).where(Execution.project_id == project.id)),
        latest_execution=latest)


@router.get("/projects/{project_id}/config", response_model=ConfigOut)
def get_config(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    cfg = latest_config(db, project)
    if cfg is None:
        raise HTTPException(404, "No configuration yet")
    return cfg


@router.get("/projects/{project_id}/configs", response_model=list[ConfigOut])
def config_history(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(ProjectConfig).where(ProjectConfig.project_id == project.id)
                      .order_by(ProjectConfig.version.desc())).all()


@router.put("/projects/{project_id}/config", response_model=ConfigOut)
def put_config(body: ConfigSettings, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    cfg = save_config(db, project, body)
    db.commit()
    return cfg


@router.get("/projects/{project_id}/sources", response_model=list[SourceOut])
def list_sources(project: Project = Depends(get_project)):
    return project.sources


def _not_a_file(body: SourceIn) -> None:
    """A file is only added by uploading it, or a source could point at someone else's."""
    if body.source_type == SourceType.FILE:
        raise HTTPException(422, "Import the file instead.")


@router.post("/projects/{project_id}/sources", response_model=SourceOut, status_code=201)
def add_source(body: SourceIn, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    _not_a_file(body)
    try:
        validate_url(body.url)                        # SSRF check #1, at registration (DQ-03)
    except UnsafeURLError as e:
        raise HTTPException(422, f"Unsafe URL refused: {e}") from e
    src = DataSource(project_id=project.id, **body.model_dump(mode="json"))
    db.add(src)
    db.commit()
    return src


@router.patch("/projects/{project_id}/sources/{source_id}", response_model=SourceOut)
def update_source(source_id: UUID, body: SourceIn, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    src = db.get(DataSource, source_id)
    if src is None or src.project_id != project.id:
        raise HTTPException(404, "Source not found")
    if src.source_type == SourceType.FILE.value:
        raise HTTPException(422, "An imported file cannot be edited: import it again.")
    _not_a_file(body)
    try:
        validate_url(body.url)
    except UnsafeURLError as e:
        raise HTTPException(422, f"Unsafe URL refused: {e}") from e
    for k, v in body.model_dump(mode="json").items():
        setattr(src, k, v)
    db.commit()
    return src


@router.delete("/projects/{project_id}/sources/{source_id}", status_code=204)
def delete_source(source_id: UUID, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    src = db.get(DataSource, source_id)
    if src is None or src.project_id != project.id:
        raise HTTPException(404, "Source not found")
    db.delete(src)
    db.commit()
    return Response(status_code=204)


def validation_errors(db: Session, project: Project) -> list[str]:
    errors = []
    cfg = latest_config(db, project)
    if cfg is None or not read_settings(cfg).objective.strip():
        errors.append("Define the project's objective.")
    if not any(s.status == "active" for s in project.sources):
        errors.append("Add at least one source.")
    for s in project.sources:
        if s.status != "active":
            continue
        if s.source_type in (SourceType.STATIC_PAGE.value, SourceType.DYNAMIC_PAGE.value) and not (s.extraction_schema or {}).get("baseSelector"):
            errors.append(f"Source '{s.name}' has no extraction schema (what to read on the page).")
    return errors


@router.post("/projects/{project_id}/validate", response_model=ValidationOut)
def validate_project(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    errors = validation_errors(db, project)
    return ValidationOut(valid=not errors, errors=errors)


@router.get("/projects/{project_id}/executions", response_model=list[ExecutionOut])
def list_executions(project: Project = Depends(get_project), db: Session = Depends(get_db)):
    return db.scalars(select(Execution).where(Execution.project_id == project.id)
                      .order_by(Execution.created_at.desc())).all()
