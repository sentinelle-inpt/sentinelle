"""Planner: objective in plain language -> ProjectPlan."""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ValidationError

from sentinelle_contracts import AnalysisType, PlanSuggestion, ProjectPlan, UnsafeURLError, plan_item, validate_url
from sentinelle_llm import LLMRequest, load_prompt, untrusted

from .framework import AgentSpec, Budget, State, Toolbox

Confidence = Literal["high", "medium", "low"]


# What the model fills in. Flat lists and required fields: small local models manage it, and strict schemas accept it.
class Why(BaseModel):
    reason: str
    confidence: Confidence


class DraftScope(Why):
    countries_iso2: list[str]
    languages_iso639: list[str]
    currency_iso4217: str
    timezone_iana: str
    last_days: Optional[int]


class DraftCompetitor(Why):
    name: str
    website: Optional[str]


class DraftUnit(BaseModel):
    written_as: str
    unit: str


class DraftAttribute(BaseModel):
    key: str
    label: str
    type: Literal["string", "number", "quantity", "money", "date", "boolean", "text"]
    is_metric: bool
    units: list[DraftUnit]


class DraftEntity(Why):
    key: str
    label: str
    attributes: list[DraftAttribute]
    variant_on: list[str]
    ignore_words: list[str]


class DraftSource(Why):
    name: str
    url: str
    type: Literal["static_page", "dynamic_page", "rss_feed"]
    competitor: Optional[str]
    country_iso2: Optional[str]


class DraftNews(Why):
    query: str
    language_iso639: Optional[str]
    country_iso2: Optional[str]


class DraftKeyword(Why):
    text: str


class DraftKpi(Why):
    label: str
    metric: str
    aggregation: Literal["avg", "min", "max", "median", "count", "latest"]


class DraftAnalysis(Why):
    module: str


class DraftChart(Why):
    title: str
    chart: Literal["line", "bar", "heatmap", "table"]
    metric: str
    aggregation: Literal["avg", "min", "max", "median", "count", "latest"]
    by: list[Literal["competitor", "entity", "variant", "country", "day", "week", "month"]]


class DraftSchedule(Why):
    frequency: Literal["hourly", "daily", "weekly", "monthly"]
    hour: int


class PlanDraft(BaseModel):
    project_name: str
    industry: str
    scope: DraftScope
    entity: DraftEntity
    competitors: list[DraftCompetitor]
    sources: list[DraftSource]
    news_queries: list[DraftNews]
    keywords: list[DraftKeyword]
    kpis: list[DraftKpi]
    analyses: list[DraftAnalysis]
    charts: list[DraftChart]
    schedule: DraftSchedule
    warnings: list[str]


def to_plan(d: PlanDraft) -> ProjectPlan:
    """Check every suggestion separately: one bad line is dropped and reported, the rest of the plan survives."""
    out: list[PlanSuggestion] = []
    dropped: list[str] = []

    def add(why: Why, shown: str, /, **item: object) -> None:
        try:
            out.append(PlanSuggestion(item=plan_item.validate_python(item), reason=why.reason, confidence=why.confidence))
        except ValidationError as e:
            dropped.append(f"{shown}: {e.errors(include_input=False)[0]['msg']}")

    metrics = {a.key for a in d.entity.attributes if a.is_metric} | {"availability"}
    s = d.scope
    add(s, "scope", kind="scope", countries=[c.upper() for c in s.countries_iso2], languages=[x.lower() for x in s.languages_iso639],
        currency=s.currency_iso4217.upper(), timezone=s.timezone_iana, last_days=s.last_days)
    e = d.entity
    keys = [a.key for a in e.attributes]
    add(e, e.label, kind="entity_type", key=e.key, label=e.label, name_from=keys[0] if keys else "name",
        attributes=[{"key": a.key, "label": a.label, "type": a.type, "metric": a.is_metric, "required": i == 0,
                     "units": {u.written_as: u.unit for u in a.units}} for i, a in enumerate(e.attributes)],
        variant_on=[v for v in e.variant_on if v in keys and v != keys[0]], ignore_words=e.ignore_words)
    for c in _unique(d.competitors, lambda c: c.name.lower()):
        add(c, c.name, kind="competitor", name=c.name, website=c.website)
    for src in _unique(d.sources, lambda x: x.url):
        try:
            validate_url(src.url, resolve=False)
        except UnsafeURLError as err:
            dropped.append(f"{src.name}: {err}")
            continue
        add(src, src.name, kind="source", name=src.name, url=src.url, source_type=src.type, competitor=src.competitor,
            country=src.country_iso2.upper() if src.country_iso2 else None)
    for n in _unique(d.news_queries, lambda x: x.query.lower()):
        add(n, n.query, kind="news_query", query=n.query, language=n.language_iso639, country=n.country_iso2)
    for k in _unique(d.keywords, lambda x: x.text.lower()):
        add(k, k.text, kind="keyword", text=k.text)
    for a in _unique(d.analyses, lambda x: x.module):
        add(a, a.module, kind="analysis", module=a.module)
    for kpi in d.kpis:
        if kpi.metric not in metrics:
            dropped.append(f"{kpi.label}: unknown metric '{kpi.metric}'")
            continue
        add(kpi, kpi.label, kind="kpi", label=kpi.label, metric=kpi.metric, aggregation=kpi.aggregation)
    for ch in d.charts:
        if ch.metric not in metrics:
            dropped.append(f"{ch.title}: unknown metric '{ch.metric}'")
            continue
        add(ch, ch.title, kind="chart", title=ch.title, chart=ch.chart, metric=ch.metric, aggregation=ch.aggregation, by=ch.by)
    add(d.schedule, "schedule", kind="schedule", frequency=d.schedule.frequency, hour=d.schedule.hour)
    return ProjectPlan(name=d.project_name[:160] if len(d.project_name) > 1 else "New project", industry=d.industry[:120],
                       suggestions=out, warnings=[*d.warnings, *(f"Left out: {x}" for x in dropped)])


def _unique(items: list, key) -> list:  # type: ignore[no-untyped-def, type-arg]
    return list({key(i): i for i in reversed(items)}.values())[::-1]


LANGUAGES = {"fr": "French", "en": "English", "ar": "Arabic"}


def propose(state: State, box: Toolbox) -> State:
    prompt = load_prompt("planner")
    system = prompt.render(language=LANGUAGES.get(state.get("language", "en"), "English"), today=date.today().isoformat(),
                           analyses=", ".join(a.value for a in AnalysisType))
    draft = box.llm.structured("plan", LLMRequest(system, untrusted(state["objective"]), prompt_version=prompt.id), PlanDraft)
    return {"draft": draft.model_dump(mode="json")}


def check(state: State, box: Toolbox) -> State:
    plan = to_plan(PlanDraft.model_validate(state["draft"]))
    return {"plan": plan.model_dump(mode="json"), "draft": None}


PLANNER = AgentSpec(
    name="planner", purpose="Turns an objective into a project plan to review.",
    steps=(("propose", propose), ("check", check)),
    permissions=("reads the objective you typed",), budget=Budget(seconds=300, tokens=120_000))
