"""Runs agents in the background and keeps their log, their cost and their state."""
from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import BackgroundTasks
from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from data_engine.acquisition.extraction import PageRules, RuleField, simplify_html, try_rules
from data_engine.common.storage import get_storage
from sentinelle_agents import AGENTS, AgentError, Toolbox, run_agent
from sentinelle_contracts import ProjectPlan
from sentinelle_llm import LLMError

from .core.config import settings
from .core.crossing import organisations
from .dashboards import catalogue, save_design
from .delivery import queue
from .llm import gateway
from .models import AgentRun, AgentStep, AnalysisResult, DataSource, Execution, LlmCall, MatchReview, PageChange, PlanSuggestion, Project, SourceProposal
from .pipeline import tenant_session
from .worker import celery_app

log = logging.getLogger("sentinelle.agents")
_session: Callable[[str], AbstractContextManager[Session]] = tenant_session
Tools = dict[str, Callable[..., Any]]


def tools_for(db: Session, run: AgentRun) -> Tools:
    return TOOLS[run.agent](db, run) if run.agent in TOOLS else {}


def _scout_tools(db: Session, run: AgentRun) -> Tools:
    from data_engine.acquisition.discovery import probe

    from .search import web_search
    return {"web_search": web_search,
            "probe": lambda urls: [{**p.model_dump(mode="json"), "usable": p.usable} for p in probe(urls)]}


def _extractor_tools(db: Session, run: AgentRun) -> Tools:
    """Bound to the source of this run: the agent cannot name another page or file."""
    source = db.get(DataSource, UUID(run.input["source_id"]))
    if source is None or source.project_id != run.project_id:
        raise AgentError("The source no longer exists.")
    key, storage = f"samples/{run.project_id}/{source.id}/{run.id}.html", get_storage()

    def read_page(source_id: str) -> dict[str, str]:
        from data_engine.acquisition.agent import fetch_page
        try:
            html = fetch_page(source.url, source.wait_for)
        except ValueError as e:
            raise AgentError(f"The page could not be read: {e}") from e
        storage.put(key, html.encode(), "text/html")
        return {"html": simplify_html(html), "key": key}

    def test_rules(rules: dict[str, Any], key: str) -> dict[str, Any]:
        try:
            page = PageRules(name=source.name[:80], base_selector=rules["base_selector"], fields=[
                RuleField(**{k: v for k, v in f.items() if v is not None}) for f in rules["fields"]])
        except ValidationError as e:
            return {"problems": [x["msg"] for x in e.errors(include_input=False)[:5]]}
        out = try_rules(page, storage.get(f"samples/{run.project_id}/{source.id}/{run.id}.html").decode(), (run.input["name_from"],))
        return {"problems": list(out.problems), "rules": page.schema_dict(), "rows": out.rows[:5], "items": len(out.rows), "filled": out.filled}
    return {"read_page": read_page, "try_rules": test_rules}


def _designer_tools(db: Session, run: AgentRun) -> Tools:
    project = db.get(Project, run.project_id)
    if project is None:
        raise AgentError("The project no longer exists.")
    return {"catalogue": lambda: catalogue(db, project)}


def _writer_tools(db: Session, run: AgentRun) -> Tools:
    def findings() -> list[dict[str, Any]]:
        last = db.scalar(select(Execution.id).where(Execution.project_id == run.project_id, Execution.status.in_(["completed", "partially_completed"]))
                         .order_by(Execution.created_at.desc()).limit(1))
        out: list[dict[str, Any]] = []
        for r in db.scalars(select(AnalysisResult).where(AnalysisResult.execution_id == last, AnalysisResult.analysis_type != "briefing")):
            for f in r.payload.get("findings", [])[:8]:
                links = [e["source_url"] for e in f.get("evidence", []) if str(e.get("source_url", "")).startswith("http")]
                out.append({"id": f"f{len(out) + 1}", "analysis": r.analysis_type, "title": f["title"], "detail": f["detail"], "confidence": f["confidence"],
                            "source_url": links[0] if links else ""})
        return out[:60]
    return {"findings": findings}


def _matcher_tools(db: Session, run: AgentRun) -> Tools:
    def pairs() -> list[dict[str, str]]:
        rows = db.scalars(select(MatchReview).where(MatchReview.project_id == run.project_id, MatchReview.status == "pending", MatchReview.opinion.is_(None))
                          .order_by(MatchReview.score.desc()).limit(100))
        return [{"id": str(r.id), "a": r.name_a, "b": r.name_b} for r in rows]
    return {"pairs": pairs}


def _save_opinions(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    for o in state["opinions"]:
        r = db.get(MatchReview, UUID(o["id"]))
        if r and r.project_id == run.project_id and r.status == "pending":
            r.opinion, r.opinion_reason = o["answer"], o["reason"]
    return {"compared": len(state["opinions"])}


def _keep_text(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    out = {k: state[k] for k in ("segments", "sources", "dropped")}
    if run.agent == "analyst":
        return out
    if not state.get("approved"):
        return {**out, "approved": False}
    project = db.get(Project, run.project_id)
    text = "".join(s["text"] for s in state["segments"])
    message = {"type": "report", "id": str(run.id), "project": project.name if project else "", "title": "Report", "items": state["sources"],
               "lines": [x.strip() for x in text.split("\n") if x.strip()]}
    return {**out, "approved": True, "sent_to": queue(db, message, None)}


TOOLS: dict[str, Callable[[Session, AgentRun], Tools]] = {"scout": _scout_tools, "extractor": _extractor_tools, "designer": _designer_tools,
                                                                 "analyst": _writer_tools, "report_writer": _writer_tools, "matcher": _matcher_tools}


# ---- what to do with the result of each agent
def _save_plan(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    plan = ProjectPlan.model_validate(state["plan"])
    for i, s in enumerate(plan.suggestions):
        db.add(PlanSuggestion(run_id=run.id, position=i, kind=s.item.kind, proposed=s.item.model_dump(mode="json"),
                              reason=s.reason, confidence=s.confidence))
    return {"name": plan.name, "industry": plan.industry, "warnings": plan.warnings}


def _save_proposals(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    known = set(db.scalars(select(SourceProposal.url).where(SourceProposal.project_id == run.project_id)))
    count = usable = 0
    for c in state["proposals"]:
        p = c["probe"]
        if c["url"] in known or len(c["url"]) > 1000:
            continue
        known.add(c["url"])
        country = (c["country_iso2"] or "").upper()
        db.add(SourceProposal(project_id=run.project_id, run_id=run.id, name=c["name"][:160] or c["url"][:160], url=c["url"],
                              source_type=c["type"], competitor=(c["competitor"] or "")[:120] or None,
                              country=country if len(country) == 2 and country.isalpha() else None, reason=c["reason"],
                              confidence=c["confidence"], robots=p["robots"], reachable=p["reachable"], note=p["note"], title=p["title"]))
        count, usable = count + 1, usable + p["usable"]
    return {"proposed": count, "usable": usable}


def _apply_rules(db: Session, run: AgentRun, state: dict[str, Any]) -> dict[str, Any]:
    if not state.get("approved"):
        return {"approved": False}
    source = db.get(DataSource, UUID(run.input["source_id"]))
    if source is None:
        raise AgentError("The source no longer exists.")
    crawl = (source.extraction_schema or {}).get("crawl")       # how many pages to read: not the business of the rules
    source.extraction_schema = state["rules"] if crawl is None else {**state["rules"], "crawl": crawl}
    for change in db.scalars(select(PageChange).where(PageChange.source_id == source.id, PageChange.kind == "drift")):
        change.resolved = True
    return {"approved": True, "items": state["items"]}


FINISH: dict[str, Callable[[Session, AgentRun, dict[str, Any]], dict[str, Any]]] = {
    "planner": _save_plan, "scout": _save_proposals, "extractor": _apply_rules, "designer": save_design, "analyst": _keep_text, "report_writer": _keep_text,
    "matcher": _save_opinions}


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
        if run is None:
            return
        mine = db.execute(update(AgentRun).where(AgentRun.id == run.id, AgentRun.status.in_(["pending", "waiting"]))
                          .values(status="running", touched_at=datetime.now(timezone.utc)).execution_options(synchronize_session=False))
        db.commit()
        if mine.rowcount != 1:  # type: ignore[attr-defined]
            return                                      # another worker has it, or it is over
        db.refresh(run)
        position = db.scalar(select(func.count()).select_from(AgentStep).where(AgentStep.run_id == run.id)) or 0

        def note(kind: str, name: str, detail: dict[str, Any]) -> None:
            nonlocal position
            position += 1
            db.add(AgentStep(run_id=run.id, position=position, kind=kind, name=name, detail=detail))
            run.touched_at = datetime.now(timezone.utc)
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
        except (LLMError, AgentError) as e:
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


STALLED_AFTER, MAX_RESTARTS = timedelta(minutes=20), 2          # longer than any agent may run


@celery_app.task(name="agents.recover")  # type: ignore[untyped-decorator]
def recover() -> int:
    """A worker that dies leaves its run "running" for ever. The run starts again after its last finished step.
    An answer given just before the crash is not kept: the agent asks again."""
    limit, count = datetime.now(timezone.utc) - STALLED_AFTER, 0
    for org in organisations("stalled_runs", limit):
        with _session(org) as db:
            for run in db.scalars(select(AgentRun).where(AgentRun.status.in_(["running", "pending"]), AgentRun.touched_at <= limit)).all():
                again = run.restarts < MAX_RESTARTS
                mine = db.execute(update(AgentRun).where(AgentRun.id == run.id, AgentRun.touched_at == run.touched_at).values(
                    status="pending" if again else "failed", restarts=AgentRun.restarts + 1, touched_at=datetime.now(timezone.utc),
                    error=None if again else "The agent stopped several times without finishing.").execution_options(synchronize_session=False))
                db.commit()
                if again and mine.rowcount == 1:  # type: ignore[attr-defined]
                    if settings.celery_eager:
                        run_agent_task(str(run.id), org)
                    else:
                        run_agent_task.delay(str(run.id), org)
                    count += 1
    return count
