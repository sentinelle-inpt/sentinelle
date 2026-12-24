"""A project plan: what the Planner proposes and the user reviews, line by line."""
from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import AfterValidator, BaseModel, Field, TypeAdapter

from .enums import AnalysisType, SourceType
from .models import (AnalysisSettings, ChartSpec, CollectionSettings, Competitor, DateRange, EntityType, Kpi, NewsQuery,
                     ProjectConfig, ScheduleSpec, country_codes, generic_entity_type, known_timezone)

Confidence = Literal["high", "medium", "low"]


class ScopeItem(BaseModel):
    kind: Literal["scope"] = "scope"
    countries: Annotated[list[str], AfterValidator(country_codes)] = Field(default_factory=list)
    languages: list[Annotated[str, Field(pattern=r"^[a-z]{2}$")]] = Field(default_factory=list)
    currency: str = Field(default="MAD", pattern=r"^[A-Z]{3}$")
    timezone: Annotated[str, AfterValidator(known_timezone)] = "UTC"
    last_days: Optional[int] = Field(default=None, ge=1, le=3650)


class CompetitorItem(Competitor):
    kind: Literal["competitor"] = "competitor"


class EntityItem(EntityType):
    kind: Literal["entity_type"] = "entity_type"


class SourceItem(BaseModel):
    kind: Literal["source"] = "source"
    name: str = Field(min_length=1, max_length=160)
    url: str = Field(max_length=1000)
    source_type: SourceType = SourceType.STATIC_PAGE
    competitor: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, pattern=r"^[A-Z]{2}$")


class NewsItem(NewsQuery):
    kind: Literal["news_query"] = "news_query"


class KeywordItem(BaseModel):
    kind: Literal["keyword"] = "keyword"
    text: str = Field(min_length=1, max_length=120)


class KpiItem(Kpi):
    kind: Literal["kpi"] = "kpi"


class AnalysisItem(BaseModel):
    kind: Literal["analysis"] = "analysis"
    module: AnalysisType


class ChartItem(ChartSpec):
    kind: Literal["chart"] = "chart"


class ScheduleItem(ScheduleSpec):
    kind: Literal["schedule"] = "schedule"


PlanItem = Annotated[Union[ScopeItem, CompetitorItem, EntityItem, SourceItem, NewsItem, KeywordItem, KpiItem, AnalysisItem,
                           ChartItem, ScheduleItem], Field(discriminator="kind")]
plan_item: TypeAdapter[PlanItem] = TypeAdapter(PlanItem)


class PlanSuggestion(BaseModel):
    item: PlanItem
    reason: str = ""
    confidence: Confidence = "medium"


class ProjectPlan(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    industry: str = ""
    suggestions: list[PlanSuggestion]
    warnings: list[str] = Field(default_factory=list)


def compile_plan(objective: str, items: list[PlanItem]) -> tuple[ProjectConfig, list[SourceItem]]:
    """What the user accepted -> a configuration and its sources. No model is involved here.
    Raises ValueError, in words for the user, when the lines contradict each other."""
    def pick(cls: type) -> list:
        return [i for i in items if isinstance(i, cls)]

    def plain(i: BaseModel) -> dict:
        return i.model_dump(exclude={"kind"})

    scope = (pick(ScopeItem) or [ScopeItem()])[-1]
    schedule = pick(ScheduleItem)
    entities = [EntityType(**plain(e)) for e in pick(EntityItem)] or [generic_entity_type()]
    metrics = {a.key for e in entities for a in e.attributes if a.metric} | {"availability"}
    for used in [*pick(KpiItem), *pick(ChartItem)]:
        if used.metric not in metrics:
            title = used.label if isinstance(used, KpiItem) else used.title
            raise ValueError(f"'{title}' uses '{used.metric}', which is no longer measured. Remove it or choose: "
                             f"{', '.join(sorted(metrics))}.")
    modules = list(dict.fromkeys([AnalysisType.COMPETITOR_COMPARISON, *(a.module for a in pick(AnalysisItem))]))
    config = ProjectConfig(
        objective=objective,
        entity_types=entities,
        collection=CollectionSettings(countries=scope.countries, languages=scope.languages, timezone=scope.timezone,
                                      keywords=[k.text for k in pick(KeywordItem)], date_range=DateRange(last_days=scope.last_days)),
        analysis=AnalysisSettings(modules=modules, currency=scope.currency),
        competitors=[Competitor(**plain(c)) for c in pick(CompetitorItem)],
        news_queries=[NewsQuery(**plain(n)) for n in pick(NewsItem)],
        kpis=[Kpi(**plain(k)) for k in pick(KpiItem)],
        charts=[ChartSpec(**plain(c)) for c in pick(ChartItem)],
        schedule=ScheduleSpec(**plain(schedule[-1])) if schedule else None)
    return config, pick(SourceItem)
