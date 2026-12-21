"""Pydantic v2 data contracts.

Rule: a stage never imports another stage's code. It receives and returns these models.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from .enums import AnalysisType, RecordType, SourceType, TaskStatus


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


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


class CollectionSettings(BaseModel):
    """WHAT to retrieve (separate from analysis settings, as the architecture requires)."""
    topics: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    geography: Optional[str] = None
    language: Optional[str] = None
    time_range_days: Optional[int] = None
    max_items_per_source: int = 200


class AnalysisSettings(BaseModel):
    """WHAT to do with the collected data (user stays in control of analyses, R-16)."""
    modules: list[AnalysisType] = Field(default_factory=lambda: [AnalysisType.COMPETITOR_COMPARISON])
    currency: str = "MAD"


class ProjectConfig(BaseModel):
    """The JSON stored in PROJECT_CONFIG.settings. Immutable once an execution uses it."""
    objective: str = ""
    collection: CollectionSettings = Field(default_factory=CollectionSettings)
    analysis: AnalysisSettings = Field(default_factory=AnalysisSettings)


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
class ProcessedRecord(BaseModel):
    """Cleaned record (PROCESSED_RECORD), always linked to its raw record."""
    processed_id: UUID = Field(default_factory=uuid4)
    raw_record_id: UUID
    execution_id: UUID
    source_id: UUID
    competitor: Optional[str] = None
    record_type: RecordType = RecordType.PRODUCT_OFFER
    entity: Optional[str] = None              # canonical product / topic name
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
