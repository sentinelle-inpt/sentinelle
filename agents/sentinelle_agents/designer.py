"""Dashboard Designer and "ask your data": words -> queries made of known names. The program runs them, not the model."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, ValidationError

from sentinelle_contracts import DashboardSpec, SemanticQuery, Widget
from sentinelle_llm import Gateway, LLMRequest, load_prompt, untrusted

from .framework import AgentError, AgentSpec, Budget, State, Toolbox

Group = Literal["competitor", "entity", "variant", "country", "day", "week", "month"]
LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic"}


class DraftFilter(BaseModel):
    field: Literal["competitor", "entity", "variant", "country"]
    values: list[str]
    exclude: bool


class DraftQuery(BaseModel):
    metric: str
    aggregation: Literal["avg", "min", "max", "median", "count", "latest"]
    by: list[Group]
    filters: list[DraftFilter]
    last_days: Optional[int]


class DraftWidget(DraftQuery):
    title: str
    type: Literal["kpi", "line", "bar", "heatmap", "table"]


class DashboardDraft(BaseModel):
    title: str
    widgets: list[DraftWidget]


class QuestionDraft(BaseModel):
    possible: bool
    why_not: str
    title: str
    type: Literal["kpi", "line", "bar", "heatmap", "table"]
    query: Optional[DraftQuery]


def to_query(d: DraftQuery, catalogue: dict[str, Any]) -> SemanticQuery:
    """Names are compared with the project's own lists: an invented one is refused, never searched for."""
    if d.metric not in catalogue["metrics"]:
        raise ValueError(f"unknown metric '{d.metric}'")
    for f in d.filters:
        if unknown := [v for v in f.values if v not in catalogue["values"].get(f.field, [])]:
            raise ValueError(f"unknown {f.field} '{unknown[0]}'")
    return SemanticQuery.model_validate({
        "metric": d.metric, "aggregation": d.aggregation, "by": d.by, "range": {"last_days": d.last_days},
        "filters": [{"field": f.field, "op": "not_in" if f.exclude else "in", "value": f.values} for f in d.filters if f.values]})


def why(e: ValueError) -> str:
    return str(e.errors(include_input=False)[0]["msg"]) if isinstance(e, ValidationError) else str(e)


def describe(catalogue: dict[str, Any]) -> dict[str, str]:
    return {"metrics": "; ".join(f"{k} ({v})" for k, v in catalogue["metrics"].items()),
            "values": untrusted("\n".join(f"{k}: {' | '.join(v[:60])}" for k, v in catalogue["values"].items()))}


def propose(state: State, box: Toolbox) -> State:
    catalogue, prompt = box.use("catalogue"), load_prompt("dashboard")
    system = prompt.render(language=LANGUAGES.get(state.get("language", "en"), "English"), **describe(catalogue))
    draft = box.llm.structured("plan", LLMRequest(system, untrusted(state["request"]), prompt_version=prompt.id), DashboardDraft)
    return {"draft": draft.model_dump(mode="json"), "catalogue": catalogue}


def check(state: State, box: Toolbox) -> State:
    draft, widgets, dropped = DashboardDraft.model_validate(state["draft"]), [], []
    for w in draft.widgets[:24]:
        try:
            widgets.append(Widget(type=w.type, title=w.title[:160] or w.metric, query=to_query(w, state["catalogue"]), wide=w.type in ("line", "heatmap")))
        except ValueError as e:
            dropped.append(f"{w.title}: {why(e)}")
    if not widgets:
        raise AgentError("No usable chart was proposed. Describe what you want to follow in other words.")
    spec = DashboardSpec(title=draft.title[:160] or "Dashboard", widgets=widgets)
    return {"spec": spec.model_dump(mode="json"), "dropped": dropped, "draft": None, "catalogue": None}


DESIGNER = AgentSpec(
    name="designer", purpose="Builds a dashboard from a request in plain language.", steps=(("propose", propose), ("check", check)),
    tools=("catalogue",), permissions=("reads the names of metrics, competitors, items and countries, not their values",),
    budget=Budget(seconds=240, tokens=60_000))


def translate(llm: Gateway, question: str, catalogue: dict[str, Any], language: str) -> tuple[Widget | None, str]:
    """(chart to show, "") or (None, why the data cannot answer)."""
    prompt = load_prompt("question")
    system = prompt.render(language=LANGUAGES.get(language, "English"), today=date.today().isoformat(), **describe(catalogue))
    d = llm.structured("chat", LLMRequest(system, untrusted(question), prompt_version=prompt.id), QuestionDraft)
    if not d.possible or d.query is None:
        return None, d.why_not[:500]
    try:
        return Widget(type=d.type, title=d.title[:160] or question[:160], query=to_query(d.query, catalogue)), ""
    except ValueError as e:
        return None, why(e)
