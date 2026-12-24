"""What a chart may ask, and what a dashboard is. This is all that a model can produce: names from a list, never SQL."""
from __future__ import annotations

from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import KEY, Aggregation, DateRange, Dimension

FilterField = Literal["competitor", "entity", "variant", "country"]
WidgetType = Literal["kpi", "line", "bar", "heatmap", "table", "text"]
TIME = ("day", "week", "month")


class QueryFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: FilterField
    op: Literal["in", "not_in"] = "in"
    value: list[str] = Field(min_length=1, max_length=50)


class SemanticQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: str = Field(pattern=KEY)
    aggregation: Aggregation = "avg"
    by: list[Dimension] = Field(default_factory=list, max_length=2)
    filters: list[QueryFilter] = Field(default_factory=list, max_length=10)
    currency: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")       # default: the project's
    range: DateRange = Field(default_factory=DateRange)

    @model_validator(mode="after")
    def _sensible(self) -> SemanticQuery:
        if len(set(self.by)) != len(self.by) or sum(d in TIME for d in self.by) > 1:
            raise ValueError("group by two different dimensions, at most one of them a period")
        return self


class Widget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(default_factory=lambda: uuid4().hex[:8], pattern=r"^[a-z0-9]{1,16}$")
    type: WidgetType
    title: str = Field(min_length=1, max_length=160)
    query: Optional[SemanticQuery] = None
    text: str = Field(default="", max_length=4000)
    wide: bool = False

    @model_validator(mode="after")
    def _complete(self) -> Widget:
        if self.type == "text":
            if self.query or not self.text.strip():
                raise ValueError(f"'{self.title}': a text block needs text and no query")
            return self
        if self.query is None:
            raise ValueError(f"'{self.title}' needs a query")
        by = self.query.by
        if self.type == "kpi" and by:
            raise ValueError(f"'{self.title}': a key figure is one number and cannot be grouped")
        if self.type == "line" and not any(d in TIME for d in by):
            raise ValueError(f"'{self.title}': a line needs day, week or month")
        if self.type == "heatmap" and len(by) != 2:
            raise ValueError(f"'{self.title}': a heatmap needs two dimensions")
        if self.type == "bar" and not by:
            raise ValueError(f"'{self.title}': bars need a dimension")
        return self


class DashboardSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    widgets: list[Widget] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def _unique_ids(self) -> DashboardSpec:
        if len({w.id for w in self.widgets}) != len(self.widgets):
            raise ValueError("two widgets have the same id")
        return self
