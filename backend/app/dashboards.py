"""Dashboards: versions, a first one made from the configuration, and what the Designer may know."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from sentinelle_agents import AgentError
from sentinelle_contracts import DashboardSpec, SemanticQuery, Widget
from sentinelle_contracts import ProjectConfig as Config

from .models import AgentRun, Dashboard, DashboardVersion, Project
from .semantic import dimension_values, metrics_of, settings_of


def catalogue(db: Session, project: Project) -> dict[str, Any]:
    """Names only: no price ever reaches the model that draws the dashboard."""
    metrics = metrics_of(settings_of(db, project))
    return {"metrics": {k: f"{m.label}, {m.type}" for k, m in metrics.items()}, "values": dimension_values(db, project.id)}


def save_version(db: Session, dashboard: Dashboard, spec: DashboardSpec, user_id: UUID | None) -> None:
    dashboard.version = (dashboard.version or 0) + 1
    dashboard.title = spec.title
    db.add(dashboard)
    db.flush()
    db.add(DashboardVersion(dashboard_id=dashboard.id, version=dashboard.version, spec=spec.model_dump(mode="json"), user_id=user_id))


def starter(cfg: Config, title: str) -> DashboardSpec:
    """Without any AI: the figures and charts accepted in the plan, or a sensible default for each metric."""
    known = metrics_of(cfg)
    widgets = [Widget(type="kpi", title=k.label, query=SemanticQuery(metric=k.metric, aggregation=k.aggregation)) for k in cfg.kpis if k.metric in known]
    for c in cfg.charts:
        if c.metric in known:
            try:
                widgets.append(Widget(type=c.chart, title=c.title, wide=c.chart != "bar", query=SemanticQuery(metric=c.metric, aggregation=c.aggregation, by=c.by)))
            except ValueError:
                continue                                   # e.g. a line without a period: the plan allowed it, a chart cannot draw it
    if not widgets:
        first = next((m for m in known.values() if m.type == "money"), next(iter(known.values())))
        ask = [("kpi", f"{first.label}: offers", "count", []), ("kpi", f"{first.label}: average", "latest", []), ("kpi", "Share in stock", "latest", []),
               ("bar", f"{first.label} by competitor", "latest", ["competitor"]), ("bar", "Offers by competitor", "count", ["competitor"]),
               ("heatmap", f"{first.label} by item and competitor", "latest", ["entity", "competitor"]),
               ("line", f"{first.label} over time, by item", "avg", ["day", "entity"])]
        widgets = [Widget(type=t, title=n, wide=t in ("line", "heatmap"),
                          query=SemanticQuery(metric="availability" if n == "Share in stock" else first.key, aggregation=a, by=by))
                   for t, n, a, by in ask]
    return DashboardSpec(title=title, widgets=widgets[:24])


def save_design(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    if run.project_id is None:
        raise AgentError("The project no longer exists.")
    dashboard = Dashboard(project_id=run.project_id, title="", version=0)
    save_version(db, dashboard, DashboardSpec.model_validate(state["spec"]), run.user_id)
    return {"dashboard_id": str(dashboard.id), "left_out": state["dropped"]}
