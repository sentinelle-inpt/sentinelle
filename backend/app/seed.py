"""Create the demo account and the demo project (idempotent).

    docker compose exec backend python -m app.seed            # in Docker
    python -m app.seed --site http://127.0.0.1:8765           # without Docker

Login: demo@sentinelle.ma / Demo2026!
"""
from __future__ import annotations

import argparse
import time
from uuid import uuid4

from sqlalchemy import select

from sentinelle_contracts import AnalysisSettings, AnalysisType, CollectionSettings
from sentinelle_contracts import ProjectConfig as ConfigSettings

from .api.auth import create_account
from .api.projects import latest_config, save_config
from .core.config import settings
from .core.db import SessionLocal, check_database
from .core.security import hash_password
from .core.tenancy import set_tenant
from .models import DataSource, Membership, Project, User, WorkspaceMember

EMAIL, PASSWORD = "demo@sentinelle.ma", "Demo2026!"

PRODUCT_GRID = {"name": "NovaTel products", "baseSelector": "div.product", "fields": [
    {"name": "product_name", "selector": "h2.title", "type": "text"},
    {"name": "price_raw", "selector": "p.price", "type": "text"},
    {"name": "storage", "selector": "p.storage", "type": "text"},
    {"name": "availability", "selector": "p.stock", "type": "text"},
    {"name": "product_url", "selector": "a.link", "type": "attribute", "attribute": "href"}]}
JS_OFFERS = {"name": "AtlasMobile offers", "baseSelector": "div.offer",
             "baseFields": [{"name": "sku", "type": "attribute", "attribute": "data-sku"}], "fields": [
    {"name": "product_name", "selector": "span.name", "type": "text"},
    {"name": "price_raw", "selector": "b.amount", "type": "text"},
    {"name": "storage", "selector": "span.cap", "type": "text"},
    {"name": "availability", "selector": "em.availability", "type": "text"}]}
TABLE_ROWS = {"name": "SoukPhone table", "baseSelector": "tr.row", "fields": [
    {"name": "product_name", "selector": "td.m", "type": "text"},
    {"name": "price_raw", "selector": "td.p", "type": "text"},
    {"name": "storage", "selector": "td.mem", "type": "text"},
    {"name": "availability", "selector": "td.s", "type": "text"}]}


def demo_sources(site: str) -> list[dict]:
    return [
        dict(name="NovaTel Store", competitor="NovaTel", url=f"{site}/novatel.html",
             source_type="static_page", extraction_schema=PRODUCT_GRID),
        dict(name="AtlasMobile (JavaScript site)", competitor="AtlasMobile", url=f"{site}/atlasmobile.html",
             source_type="dynamic_page", wait_for="css:div.offer", extraction_schema=JS_OFFERS),
        dict(name="SoukPhone", competitor="SoukPhone", url=f"{site}/soukphone.html",
             source_type="static_page", extraction_schema=TABLE_ROWS),
        dict(name="TechMaroc news (RSS)", competitor=None, url=f"{site}/news.xml", source_type="rss_feed"),
        dict(name="NovaTel internal page (robots.txt test)", competitor="NovaTel",
             url=f"{site}/private/internal-prices.html", source_type="static_page", extraction_schema=PRODUCT_GRID),
    ]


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
        name = "Smartphones Morocco – competitor watch (demo)"
        project = db.scalar(select(Project).where(Project.workspace_id == ws_id, Project.name == name))
        if project is None:
            project = Project(workspace_id=ws_id, name=name, industry="Consumer electronics",
                              description="Compare smartphone prices and availability across three online "
                                          "retailers (fictional demo shops served locally).")
            db.add(project)
            db.flush()
            save_config(db, project, ConfigSettings(
                objective="Compare smartphone prices and availability across Moroccan online retailers",
                collection=CollectionSettings(topics=["smartphones"], keywords=["Galaxy S26", "iPhone 17"],
                                              geography="Morocco", language="fr"),
                analysis=AnalysisSettings(modules=[AnalysisType.COMPETITOR_COMPARISON, AnalysisType.PRICE_MONITORING,
                                                   AnalysisType.SWOT, AnalysisType.TREND_DETECTION],
                                          currency="MAD")))
            for s in demo_sources(site.rstrip("/")):
                db.add(DataSource(project_id=project.id, **s))
        db.commit()
        if run:
            from .models import Execution
            from .pipeline import start_execution
            cfg = latest_config(db, project)
            ex = Execution(project_id=project.id, config_id=cfg.id, config_version=cfg.version, status="pending")
            db.add(ex)
            project.status = "active"
            db.commit()
            start_execution(ex.id, ex.organisation_id)
            for _ in range(120):
                db.refresh(ex)
                if ex.finished_at:
                    break
                time.sleep(1)
            print(f"First run: {ex.status}")
            if ex.status not in ("completed", "partially_completed"):
                raise SystemExit(1)
    print(f"Demo ready. Log in with {EMAIL} / {PASSWORD}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=settings.demo_site_url, help="base URL of the demo shops")
    ap.add_argument("--run", action="store_true", help="also launch a first execution and wait for it")
    args = ap.parse_args()
    seed(args.site, args.run)
