"""API request/response models. The frontend's TypeScript types are generated from these
(through FastAPI's OpenAPI schema), so renaming a field here is a breaking change for M2."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from sentinelle_contracts import ProjectConfig as ConfigSettings
from sentinelle_contracts import SourceType, load_template


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = ""


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105


class UserOut(ORM):
    id: UUID
    email: str
    full_name: str


# projects
class ProjectIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    industry: str = ""
    status: str = "draft"
    config: Optional[ConfigSettings] = None


class ProjectPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    status: Optional[str] = None


class ProjectOut(ORM):
    id: UUID
    workspace_id: UUID
    name: str
    description: str
    industry: str
    status: str
    created_at: datetime
    updated_at: datetime


class ConfigOut(ORM):
    id: UUID
    version: int
    settings: ConfigSettings
    created_at: datetime

    @field_validator("settings", mode="before")
    @classmethod
    def _v1(cls, v: Any) -> Any:
        from .configs import V1_TEMPLATE
        if isinstance(v, dict) and "entity_types" not in v:
            return {**v, "entity_types": load_template(V1_TEMPLATE).config.entity_types}
        return v


class SourceIn(BaseModel):
    name: str
    url: str
    source_type: SourceType = SourceType.STATIC_PAGE
    competitor: Optional[str] = None
    extraction_schema: Optional[dict[str, Any]] = None
    wait_for: Optional[str] = None
    country: Optional[str] = Field(default=None, pattern=r"^[A-Z]{2}$")
    currency: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")
    entity_type: Optional[str] = None


class SourceOut(ORM):
    id: UUID
    name: str
    url: str
    source_type: str
    competitor: Optional[str]
    extraction_schema: Optional[dict[str, Any]]
    wait_for: Optional[str]
    country: Optional[str]
    currency: Optional[str]
    entity_type: Optional[str]
    status: str


class ValidationOut(BaseModel):
    valid: bool
    errors: list[str]


# executions
class TaskOut(ORM):
    id: UUID
    source_id: Optional[UUID]
    source_name: str
    task_type: str
    status: str
    connector: Optional[str]
    records: int
    error: Optional[str]
    notes: list[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class ExecutionOut(ORM):
    id: UUID
    project_id: UUID
    config_version: int
    status: str
    stage: str
    trigger: str
    error: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class ExecutionDetail(ExecutionOut):
    tasks: list[TaskOut]
    log: list[str]
    quality: Optional[dict[str, Any]]


class OverviewOut(BaseModel):
    project: ProjectOut
    config_version: Optional[int]
    sources: int
    executions: int
    latest_execution: Optional[ExecutionOut]


# data
class RawRecordOut(ORM):
    id: UUID
    source_id: Optional[UUID]
    source_url: str
    competitor: Optional[str]
    record_type: str
    fields: dict[str, Any]
    raw_storage_key: str
    screenshot_key: Optional[str]
    content_hash: str
    collected_at: datetime


class ProcessedRecordOut(ORM):
    id: UUID
    raw_record_id: UUID
    competitor: Optional[str]
    record_type: str
    entity_type: Optional[str]
    entity: Optional[str]
    variant: Optional[str]
    country: Optional[str]
    observed_at: Optional[datetime]
    price: Optional[float]
    currency: Optional[str]
    availability: Optional[str]
    language: Optional[str]
    keywords: list[str]
    attributes: dict[str, Any]
    source_url: str


class RawPage(BaseModel):
    total: int
    items: list[RawRecordOut]


class ProcessedPage(BaseModel):
    total: int
    items: list[ProcessedRecordOut]


class AnalysisResultOut(ORM):
    id: UUID
    analysis_type: str
    config_version: int
    payload: dict[str, Any]
    created_at: datetime


class ReportOut(ORM):
    id: UUID
    format: str
    created_at: datetime


# exchange rates
class FxImportOut(BaseModel):
    imported: int
    currencies: list[str]


RawPage.model_rebuild()
ProcessedPage.model_rebuild()
