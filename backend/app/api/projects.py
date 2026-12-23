"""Projects, versioned configuration, sources and validation."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sentinelle_contracts import ProjectConfig as ConfigSettings
from sentinelle_contracts import SourceType, UnsafeURLError, validate_url

from ..core.db import get_db
from ..core.security import current_user
from ..models import DataSource, Execution, Project, ProjectConfig, User
from ..schemas import (ConfigOut, ExecutionOut, OverviewOut, ProjectIn, ProjectOut, ProjectPatch,
                       SourceIn, SourceOut, ValidationOut)
from .deps import get_project, workspace_ids

router = APIRouter(prefix="/api", tags=["projects"])


def latest_config(db: Session, project: Project) -> ProjectConfig | None:
    return db.scalar(select(ProjectConfig).where(ProjectConfig.project_id == project.id)
                     .order_by(ProjectConfig.version.desc()).limit(1))


def save_config(db: Session, project: Project, settings: ConfigSettings) -> ProjectConfig:
    """Never edits a version in place: a changed configuration becomes version N+1 (R-07)."""
    last = latest_config(db, project)
    data = settings.model_dump(mode="json")
    if last and last.settings == data:
        return last
    cfg = ProjectConfig(project_id=project.id, version=(last.version + 1) if last else 1, settings=data)
    db.add(cfg)
    return cfg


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


@router.post("/projects/{project_id}/sources", response_model=SourceOut, status_code=201)
def add_source(body: SourceIn, project: Project = Depends(get_project), db: Session = Depends(get_db)):
    try:
        validate_url(body.url)                        # SSRF check #1, at registration (DQ-03)
    except UnsafeURLError as e:
        raise HTTPException(422, f"Unsafe URL refused: {e}") from e
    src = DataSource(project_id=project.id, **body.model_dump(mode="json"))
    db.add(src)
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
    if cfg is None or not ConfigSettings(**cfg.settings).objective.strip():
        errors.append("Define the project's objective.")
    if not project.sources:
        errors.append("Add at least one source.")
    for s in project.sources:
        if s.source_type in (SourceType.STATIC_PAGE.value, SourceType.DYNAMIC_PAGE.value) and not s.extraction_schema:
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
