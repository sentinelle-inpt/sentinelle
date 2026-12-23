"""Create the demo account and the demo project (idempotent).

    docker compose exec backend python -m app.seed            # in Docker
    python -m app.seed --site http://127.0.0.1:8765           # without Docker

Login: demo@sentinelle.ma / Demo2026!
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinelle_contracts import FxRate, load_template

from .api.auth import create_account
from .configs import freeze_config, save_config
from .core.config import settings
from .core.db import SessionLocal, check_database
from .core.security import hash_password
from .core.tenancy import set_tenant
from .fx import store_rates
from .models import DataSource, Execution, Membership, Project, User, WorkspaceMember

EMAIL, PASSWORD = "demo@sentinelle.ma", "Demo2026!"

PHONES, SAAS = "retail-smartphones-demo", "saas-pricing-demo"
NAMES = {PHONES: "Smartphones Morocco – competitor watch (demo)", SAAS: "Project-management software pricing (demo)"}


def demo_sources(site: str, template: str = PHONES) -> list[dict]:
    return [{**s.model_dump(mode="json"), "url": s.url.replace("{demo_site}", site.rstrip("/"))}
            for s in load_template(template).sources]


def demo_rates() -> list[FxRate]:
    """Invented figures, labelled as such, so that the demo works without the internet."""
    today = datetime.now(timezone.utc).date()
    return [FxRate(day=today, base="EUR", quote=q, rate=r, source="demo rate, not official")
            for q, r in (("MAD", 10.8), ("USD", 1.17))]


def add_demo_project(db: Session, workspace_id: UUID, key: str, site: str) -> Project:
    project = db.scalar(select(Project).where(Project.workspace_id == workspace_id, Project.name == NAMES[key]))
    if project is None:
        t = load_template(key)
        project = Project(workspace_id=workspace_id, name=NAMES[key], industry=t.industry, description=t.description["en"])
        db.add(project)
        db.flush()
        save_config(db, project, t.config)
        db.add_all(DataSource(project_id=project.id, **s) for s in demo_sources(site, key))
        db.flush()
    return project


def _run(db: Session, project: Project) -> None:
    from .pipeline import start_execution
    cfg = freeze_config(db, project)
    ex = Execution(project_id=project.id, config_id=cfg.id, config_version=cfg.version, status="pending")
    project.status = "active"
    db.add(ex)
    db.commit()
    start_execution(ex.id, ex.organisation_id)
    for _ in range(120):
        db.refresh(ex)
        if ex.finished_at:
            break
        time.sleep(1)
    print(f"{project.name}: {ex.status}".encode("ascii", "replace").decode())
    if ex.status not in ("completed", "partially_completed"):
        raise SystemExit(1)


def seed(site: str, run: bool = False) -> None:
    check_database()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        if user is None:
            user = User(id=uuid4(), email=EMAIL, full_name="Demo Analyst", password_hash=hash_password(PASSWORD))
            create_account(db, user, org_name="Demo organisation")
        else:
            set_tenant(db, None, user.id)
            set_tenant(db, db.scalar(select(Membership.organisation_id).where(Membership.user_id == user.id)), user.id)
        ws_id = db.scalar(select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user.id))
        projects = [add_demo_project(db, ws_id, key, site) for key in (SAAS, PHONES)]
        store_rates(db, demo_rates())
        db.commit()
        if run:
            for project in projects:
                _run(db, project)
    print(f"Demo ready. Log in with {EMAIL} / {PASSWORD}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=settings.demo_site_url, help="base URL of the demo shops")
    ap.add_argument("--run", action="store_true", help="also launch a first execution and wait for it")
    args = ap.parse_args()
    seed(args.site, args.run)
