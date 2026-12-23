"""Authorization helpers: every project-owned object is checked against the caller's workspaces (R-17, R-18)."""
from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import get_db
from ..core.security import current_user
from ..models import Execution, Project, User, WorkspaceMember


def workspace_ids(db: Session, user: User) -> list[UUID]:
    return list(db.scalars(select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user.id)))


def get_project(project_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)) -> Project:
    project = db.get(Project, project_id)
    # 404 (not 403) so that a user cannot even learn that someone else's project exists
    if project is None or project.workspace_id not in workspace_ids(db, user):
        raise HTTPException(404, "Project not found")
    return project


def get_execution(execution_id: UUID, db: Session = Depends(get_db), user: User = Depends(current_user)) -> Execution:
    ex = db.get(Execution, execution_id)
    if ex is None:
        raise HTTPException(404, "Execution not found")
    project = db.get(Project, ex.project_id)
    if project is None or project.workspace_id not in workspace_ids(db, user):
        raise HTTPException(404, "Execution not found")
    return ex
