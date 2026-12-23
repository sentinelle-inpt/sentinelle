"""Runs agents in the background and keeps their log, their cost and their state."""
from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sentinelle_agents import AGENTS, Toolbox, run_agent
from sentinelle_contracts import ProjectPlan
from sentinelle_llm import LLMError

from .core.config import settings
from .llm import gateway
from .models import AgentRun, AgentStep, LlmCall, PlanSuggestion
from .pipeline import tenant_session
from .worker import celery_app

log = logging.getLogger("sentinelle.agents")
_session: Callable[[str], AbstractContextManager[Session]] = tenant_session
Tools = dict[str, Callable[..., Any]]


def tools_for(db: Session, run: AgentRun) -> Tools:
    return {}


# ---- what to do with the result of each agent
def _save_plan(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    plan = ProjectPlan.model_validate(state["plan"])
    for i, s in enumerate(plan.suggestions):
        db.add(PlanSuggestion(run_id=run.id, position=i, kind=s.item.kind, proposed=s.item.model_dump(mode="json"),
                              reason=s.reason, confidence=s.confidence))
    return {"name": plan.name, "industry": plan.industry, "warnings": plan.warnings}


FINISH: dict[str, Callable[[Session, AgentRun, dict[str, Any]], dict[str, Any]]] = {"planner": _save_plan}


def start_run(db: Session, background: BackgroundTasks, agent: str, data: dict[str, Any], *, project_id: UUID | None = None,
              user_id: UUID | None = None) -> AgentRun:
    run = AgentRun(agent=agent, input=data, state=data, project_id=project_id, user_id=user_id)
    db.add(run)
    db.commit()
    enqueue(background, run)
    return run


def enqueue(background: BackgroundTasks | None, run: AgentRun, decision: dict[str, Any] | None = None) -> None:
    if settings.celery_eager and background is not None:
        background.add_task(run_agent_task, str(run.id), str(run.organisation_id), decision)
    else:
        run_agent_task.delay(str(run.id), str(run.organisation_id), decision)


@celery_app.task(name="agents.run")  # type: ignore[untyped-decorator]
def run_agent_task(run_id: str, organisation_id: str, decision: dict[str, Any] | None = None) -> None:
    with _session(organisation_id) as db:
        run = db.get(AgentRun, UUID(run_id))
        if run is None or run.status not in ("pending", "waiting"):
            return
        run.status = "running"
        db.commit()
        position = db.scalar(select(func.count()).select_from(AgentStep).where(AgentStep.run_id == run.id)) or 0

        def note(kind: str, name: str, detail: dict[str, Any]) -> None:
            nonlocal position
            position += 1
            db.add(AgentStep(run_id=run.id, position=position, kind=kind, name=name, detail=detail))
            db.commit()

        def save(state: dict[str, Any]) -> None:
            run.state = state
            db.commit()

        spec = AGENTS[run.agent]
        try:
            box = Toolbox(spec, tools_for(db, run), gateway(db, run.project_id, run.id), note,
                          max(settings.agent_max_cost_usd - run.cost_usd, 0.0001), decision)
            out = run_agent(spec, run.state, box, save)
            if out.status == "waiting":
                run.status, run.state = "waiting", {**out.state, "_ask": {"question": out.question, "payload": out.payload}}
                note("approval", out.question, {})
            elif out.status == "failed":
                run.status, run.error = "failed", out.error
                note("error", spec.name, {"error": out.error})
            else:
                run.result = FINISH[run.agent](db, run, out.state) if run.agent in FINISH else {}
                run.status = "done"
        except LLMError as e:
            db.rollback()
            run.status, run.error = "failed", str(e)
            note("error", spec.name, {"error": str(e)})
        except Exception as e:                          # unexpected: details go to the log, not to the user
            log.exception("agent run %s failed", run_id)
            db.rollback()
            run.status, run.error = "failed", f"Unexpected problem ({type(e).__name__}). Details are in the server log."
        used = db.execute(select(func.coalesce(func.sum(LlmCall.input_tokens), 0), func.coalesce(func.sum(LlmCall.output_tokens), 0),
                                 func.coalesce(func.sum(LlmCall.cost_usd), 0.0)).where(LlmCall.run_id == run.id)).one()
        run.input_tokens, run.output_tokens, run.cost_usd = used
        if run.status != "waiting":
            run.finished_at = datetime.now(timezone.utc)
        db.commit()
