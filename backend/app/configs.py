"""Versioned project configuration: reading, saving, freezing."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sentinelle_contracts import ProjectConfig as ConfigSettings
from sentinelle_contracts import SourceSpec, load_template

from .models import DataSource, Execution, Project, ProjectConfig

V1_TEMPLATE = "retail-smartphones-demo"


def read_settings(cfg: ProjectConfig) -> ConfigSettings:
    """Configurations saved by v1 have no entity types: v1 only knew smartphones."""
    data: dict[str, Any] = cfg.settings
    if "entity_types" not in data:
        types = load_template(V1_TEMPLATE).config.entity_types
        data = {**data, "entity_types": [t.model_dump(mode="json") for t in types]}
    return ConfigSettings(**data)


def latest_config(db: Session, project: Project) -> ProjectConfig | None:
    return db.scalar(select(ProjectConfig).where(ProjectConfig.project_id == project.id)
                     .order_by(ProjectConfig.version.desc()).limit(1))


def save_config(db: Session, project: Project, settings: ConfigSettings) -> ProjectConfig:
    """Never edits a version in place: a changed configuration becomes version N+1 (R-07)."""
    last = latest_config(db, project)
    data = settings.model_dump(mode="json")
    if last and {**last.settings, "sources": None} == {**data, "sources": None}:
        return last
    cfg = ProjectConfig(project_id=project.id, version=(last.version + 1) if last else 1,
                        settings={**data, "sources": None})
    db.add(cfg)
    db.flush()
    return cfg


def source_specs(db: Session, project: Project) -> list[SourceSpec]:
    rows = db.scalars(select(DataSource).where(DataSource.project_id == project.id, DataSource.status == "active")
                      .order_by(DataSource.created_at, DataSource.name))
    return [SourceSpec.model_validate({"source_id": s.id, **{k: getattr(s, k) for k in SourceSpec.model_fields
                                                                if k != "source_id"}}) for s in rows]


def freeze_config(db: Session, project: Project) -> ProjectConfig:
    """The version an execution runs with, sources included. If the sources changed since the last run, a new
    version is created; a version that never ran is completed in place."""
    cfg = latest_config(db, project)
    if cfg is None:
        raise ValueError("the project has no configuration")
    sources = [s.model_dump(mode="json") for s in source_specs(db, project)]
    if cfg.settings.get("sources") == sources:
        return cfg
    used = db.scalar(select(func.count()).select_from(Execution).where(Execution.config_id == cfg.id))
    data = {**read_settings(cfg).model_dump(mode="json"), "sources": sources}
    if used:
        cfg = ProjectConfig(project_id=project.id, version=cfg.version + 1, settings=data)
        db.add(cfg)
    else:
        cfg.settings = data
    db.flush()
    return cfg


def new_execution(db: Session, project: Project, trigger: str = "manual") -> Execution:
    """Freeze the configuration and record the run. The caller starts it after its own commit."""
    cfg = freeze_config(db, project)
    ex = Execution(project_id=project.id, config_id=cfg.id, config_version=cfg.version, status="pending", trigger=trigger)
    db.add(ex)
    project.status = "active"
    db.commit()
    return ex
