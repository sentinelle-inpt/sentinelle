"""Pydantic v2 data contracts.

Rule: a stage never imports another stage's code. It receives and returns these models.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

from .enums import AnalysisType, RecordType, SourceType, TaskStatus


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- what is observed
AttributeType = Literal["string", "number", "quantity", "money", "enum", "date", "boolean", "url", "text"]
KEY = r"^[a-z][a-z0-9_]{0,39}$"


class AttributeSpec(BaseModel):
    """One property of an entity and how to normalise it."""
    key: str = Field(pattern=KEY)
    label: str = ""
    type: AttributeType = "string"
    fields: list[str] = Field(default_factory=list)       # names used by extraction schemas, besides `key`
    units: dict[str, str] = Field(default_factory=dict)   # quantity: written form -> unit, e.g. {"Go": "GB"}
    vocabulary: Optional[str] = None                      # enum: name of a shared vocabulary
    values: dict[str, list[str]] = Field(default_factory=dict)   # enum: label -> accepted wordings
    metric: bool = False                                  # stored as an observation, usable in charts
    required: bool = False


class EntityType(BaseModel):
    """What a project observes: a product, a pricing plan, a loan offer, a vacancy..."""
    key: str = Field(default="product", pattern=KEY)
    label: str = "Product"
    attributes: list[AttributeSpec] = Field(default_factory=list)
    name_from: str = "name"                               # attribute that names the entity
    ignore_words: list[str] = Field(default_factory=list) # not significant when matching (brand names...)
    variant_on: list[str] = Field(default_factory=list)   # a variant is only compared with the same variant
    match_threshold: int = Field(default=95, ge=50, le=100)

    @model_validator(mode="after")
    def _consistent(self) -> EntityType:
        keys = [a.key for a in self.attributes]
        if len(keys) != len(set(keys)):
            raise ValueError(f"entity type '{self.key}' has two attributes with the same key")
        if missing := {self.name_from, *self.variant_on} - set(keys):
            raise ValueError(f"entity type '{self.key}' refers to unknown attributes: {', '.join(sorted(missing))}")
        return self


def generic_entity_type() -> EntityType:
    return EntityType(attributes=[
        AttributeSpec(key="name", label="Name", fields=["product_name", "title"], required=True),
        AttributeSpec(key="price", label="Price", type="money", fields=["price_raw"], metric=True),
        AttributeSpec(key="availability", label="Availability", type="enum", vocabulary="availability", fields=["stock"]),
        AttributeSpec(key="description", label="Description", type="text", fields=["summary", "text"])])


class DateRange(BaseModel):
    """Either the last N days, or fixed dates. Empty = everything."""
    last_days: Optional[int] = Field(default=None, ge=1, le=3650)
    start: Optional[date] = None
    end: Optional[date] = None

    @model_validator(mode="after")
    def _ordered(self) -> DateRange:
        if self.start and self.end and self.start > self.end:
            raise ValueError("the date range ends before it starts")
        return self

    def bounds(self, today: date) -> tuple[Optional[date], Optional[date]]:
        if self.last_days:
            return today - timedelta(days=self.last_days), None
        return self.start, self.end

    def contains(self, moment: datetime, today: date) -> bool:
        start, end = self.bounds(today)
        day = moment.date()
        return (start is None or day >= start) and (end is None or day <= end)


# --------------------------------------------------------------------------- configuration
class SourceSpec(BaseModel):
    """A source as the pipeline sees it (DATA_SOURCE row + its extraction rules)."""
    source_id: UUID
    name: str
    url: str
    source_type: SourceType = SourceType.STATIC_PAGE
    competitor: Optional[str] = None
    # Pages: Crawl4AI CSS schema {"baseSelector": ..., "fields": [...]}
    # APIs:  {"params": {...}, "headers": {...}, "items_path": "...", "fields": {"name": "dotted.path"}}
    # RSS:   optional {"max_items": 30}
    extraction_schema: Optional[dict[str, Any]] = None
    wait_for: Optional[str] = None           # e.g. "css:div.product" for JavaScript pages
    country: Optional[str] = Field(default=None, pattern=r"^[A-Z]{2}$")     # ISO 3166
    currency: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")    # when the page shows no currency
    entity_type: Optional[str] = None        # which of the project's entity types; default: the first


def country_codes(v: list[str]) -> list[str]:
    v = [c.strip().upper() for c in v]
    if bad := [c for c in v if len(c) != 2 or not (c.isascii() and c.isalpha())]:
        raise ValueError(f"not ISO 3166 country codes: {', '.join(bad)}")
    return list(dict.fromkeys(v))


def known_timezone(v: str) -> str:
    from zoneinfo import ZoneInfo
    try:
        ZoneInfo(v)
    except Exception:
        raise ValueError(f"unknown timezone '{v}'") from None
    return v


class CollectionSettings(BaseModel):
    """WHAT to retrieve (separate from analysis settings, as the architecture requires)."""
    topics: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    geography: Optional[str] = None          # free text from v1, shown but not used
    language: Optional[str] = None           # v1: language of the project
    countries: list[str] = Field(default_factory=list)     # ISO 3166; empty = all
    languages: list[str] = Field(default_factory=list)     # ISO 639: keep only news in these; empty = all
    news_must_match: bool = False            # keep only news that contains a keyword
    timezone: str = "UTC"
    date_range: DateRange = Field(default_factory=DateRange)
    time_range_days: Optional[int] = None    # v1 name of date_range.last_days
    max_items_per_source: int = 200

    @field_validator("countries")
    @classmethod
    def _countries(cls, v: list[str]) -> list[str]:
        return country_codes(v)

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, v: str) -> str:
        return known_timezone(v)

    @model_validator(mode="after")
    def _legacy_range(self) -> CollectionSettings:
        if self.time_range_days and self.date_range == DateRange():
            self.date_range = DateRange(last_days=self.time_range_days)
        return self


class AnalysisSettings(BaseModel):
    """WHAT to do with the collected data (user stays in control of analyses, R-16)."""
    modules: list[AnalysisType] = Field(default_factory=lambda: [AnalysisType.COMPETITOR_COMPARISON])
    currency: str = Field(default="MAD", pattern=r"^[A-Z]{3}$")   # prices are compared in this currency
    near_cheapest_pct: float = Field(default=2.0, ge=0, le=100)   # "could win with a small cut"
    max_rate_age_days: int = Field(default=10, ge=0, le=366)      # an older exchange rate is not used


class Competitor(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    website: Optional[str] = Field(default=None, max_length=500)


class NewsQuery(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    language: Optional[str] = Field(default=None, pattern=r"^[a-z]{2}$")
    country: Optional[str] = Field(default=None, pattern=r"^[A-Z]{2}$")


Aggregation = Literal["avg", "min", "max", "median", "count", "latest"]
Dimension = Literal["competitor", "entity", "variant", "country", "day", "week", "month"]


class Kpi(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    metric: str = Field(pattern=KEY)
    aggregation: Aggregation = "avg"


class ChartSpec(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    chart: Literal["line", "bar", "heatmap", "table"] = "bar"
    metric: str = Field(pattern=KEY)
    aggregation: Aggregation = "avg"
    by: list[Dimension] = Field(default_factory=lambda: ["competitor"], min_length=1, max_length=2)  # type: ignore[arg-type]


class ScheduleSpec(BaseModel):
    """When to collect again, in the project's timezone."""
    frequency: Literal["hourly", "daily", "weekly", "monthly"] = "daily"
    hour: int = Field(default=6, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)
    weekday: int = Field(default=0, ge=0, le=6)              # weekly: 0 = Monday
    day: int = Field(default=1, ge=1, le=28)                 # monthly


class ProjectConfig(BaseModel):
    """The JSON stored in PROJECT_CONFIG.settings. Immutable once an execution uses it."""
    objective: str = ""
    template: Optional[str] = None
    entity_types: list[EntityType] = Field(default_factory=lambda: [generic_entity_type()], min_length=1)
    # Frozen when an execution starts, so that a past run can always be explained and repeated.
    sources: Optional[list[SourceSpec]] = None
    collection: CollectionSettings = Field(default_factory=CollectionSettings)
    analysis: AnalysisSettings = Field(default_factory=AnalysisSettings)
    competitors: list[Competitor] = Field(default_factory=list)
    news_queries: list[NewsQuery] = Field(default_factory=list)
    kpis: list[Kpi] = Field(default_factory=list)
    charts: list[ChartSpec] = Field(default_factory=list)
    schedule: Optional[ScheduleSpec] = None


class FxRate(BaseModel):
    """1 unit of `base` = `rate` units of `quote` on that day."""
    day: date
    base: str = Field(pattern=r"^[A-Z]{3}$")
    quote: str = Field(pattern=r"^[A-Z]{3}$")
    rate: float = Field(gt=0)
    source: str = Field(min_length=1, max_length=120)


# --------------------------------------------------------------------------- acquisition (M3)
class ExtractedRecord(BaseModel):
    """Raw record produced by acquisition (DATA_RECORD). Values are NOT cleaned here."""
    record_id: UUID = Field(default_factory=uuid4)
    execution_id: UUID
    project_id: UUID
    config_version: int
    source_id: UUID
    source_url: str
    competitor: Optional[str] = None
    record_type: RecordType = RecordType.PRODUCT_OFFER
    fields: dict[str, Any]
    country: Optional[str] = None
    currency: Optional[str] = None            # the source's default currency
    entity_type: Optional[str] = None
    raw_storage_key: str                      # object-storage key of the page snapshot
    screenshot_key: Optional[str] = None
    content_hash: str = ""
    collected_at: datetime = Field(default_factory=utcnow)

    def model_post_init(self, __context: Any) -> None:
        if not self.content_hash:
            blob = json.dumps(self.fields, sort_keys=True, default=str).encode()
            self.content_hash = hashlib.sha256(blob).hexdigest()[:16]


class TaskOutcome(BaseModel):
    """Result of one source task (TASK row)."""
    source_id: UUID
    source_name: str
    status: TaskStatus
    connector: Optional[str] = None
    records: int = 0
    error: Optional[str] = None
    notes: list[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class AcquisitionOutput(BaseModel):
    tasks: list[TaskOutcome]
    records: list[ExtractedRecord]
    log: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- processing (M4)
class Metric(BaseModel):
    """One measured value, exactly as published."""
    value: float
    unit: Optional[str] = None
    currency: Optional[str] = None


class ProcessedRecord(BaseModel):
    """Cleaned record (PROCESSED_RECORD), always linked to its raw record."""
    processed_id: UUID = Field(default_factory=uuid4)
    raw_record_id: UUID
    execution_id: UUID
    source_id: UUID
    competitor: Optional[str] = None
    record_type: RecordType = RecordType.PRODUCT_OFFER
    entity_type: Optional[str] = None
    entity: Optional[str] = None              # canonical name
    variant: Optional[str] = None             # e.g. "128 GB": only equal variants are compared
    country: Optional[str] = None
    observed_at: datetime = Field(default_factory=utcnow)   # publication date for news, else collection date
    metrics: dict[str, Metric] = Field(default_factory=dict)
    price: Optional[float] = None
    currency: Optional[str] = None
    availability: Optional[str] = None        # in_stock | out_of_stock | on_order | on_request | unknown
    clean_text: str = ""
    language: Optional[str] = None
    keywords: list[str] = Field(default_factory=list)
    attributes: dict[str, Any] = Field(default_factory=dict)
    source_url: str = ""
    is_duplicate: bool = False


class QualityReport(BaseModel):
    """Data-quality indicators shown in the Data Explorer."""
    raw_records: int
    processed_records: int
    duplicates_removed: int
    completeness: dict[str, float]            # field -> share of records where it is filled (0..1)
    warnings: list[str] = Field(default_factory=list)


class ProcessingOutput(BaseModel):
    records: list[ProcessedRecord]
    quality: QualityReport


# --------------------------------------------------------------------------- analytics (M5)
class Evidence(BaseModel):
    """Link from a finding back to the records that support it (R-13)."""
    processed_id: UUID
    raw_record_id: UUID
    source_url: str


class Finding(BaseModel):
    title: str
    detail: str
    confidence: str = "medium"                # low | medium | high, stated, never hidden (R-15)
    evidence: list[Evidence] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    """Output of one analytical module (ANALYSIS_RESULT.payload)."""
    analysis_type: AnalysisType
    execution_id: UUID
    config_version: int
    method_version: str = "1.0"
    summary: str
    table: list[dict[str, Any]] = Field(default_factory=list)      # main rows, ready for the UI
    secondary_table: list[dict[str, Any]] = Field(default_factory=list)  # e.g. per-competitor profile
    findings: list[Finding] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
