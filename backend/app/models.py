"""SQLAlchemy models = the Data Architecture ERD (owner: M1).

ORGANISATION - MEMBERSHIP - USER
ORGANISATION - WORKSPACE - WORKSPACE_MEMBER - PROJECT - PROJECT_CONFIG / DATA_SOURCE - EXECUTION - TASK
- COLLECTION - DATA_RECORD - PROCESSED_RECORD - ANALYSIS_RESULT - REPORT
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (JSON, Column, Date, DateTime, Float, ForeignKey, Index, Integer, String, Table, Text,
                        UniqueConstraint, Uuid)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.db import Base
from .core.tenancy import TenantOwned
from .core.vector import Embedding


def now() -> datetime:
    return datetime.now(timezone.utc)


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Organisation(Base):
    """A tenant. Every TenantOwned row belongs to exactly one."""
    __tablename__ = "organisations"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Membership(Base):
    """Which users belong to which organisation. Read before the organisation is known, so it is not
    TenantOwned; its own row-level security policy also lets users see their own memberships."""
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "organisation_id"),)
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    organisation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organisations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Workspace(TenantOwned, Base):
    __tablename__ = "workspaces"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(20), default="individual")


class WorkspaceMember(TenantOwned, Base):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("user_id", "workspace_id"),)
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(20), default="owner")


class Project(TenantOwned, Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    industry: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    configs: Mapped[list[ProjectConfig]] = relationship(back_populates="project", order_by="ProjectConfig.version",
                                                          cascade="all, delete-orphan")
    sources: Mapped[list[DataSource]] = relationship(back_populates="project", cascade="all, delete-orphan")


class ProjectConfig(TenantOwned, Base):
    """Immutable once created: editing the configuration creates a new version (R-07)."""
    __tablename__ = "project_configs"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    project: Mapped[Project] = relationship(back_populates="configs")


class DataSource(TenantOwned, Base):
    __tablename__ = "data_sources"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(20), default="static_page")
    competitor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    extraction_schema: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    wait_for: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    project: Mapped[Project] = relationship(back_populates="sources")


class Execution(TenantOwned, Base):
    __tablename__ = "executions"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_configs.id"))
    config_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    stage: Mapped[str] = mapped_column(String(30), default="queued")
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    log: Mapped[list[str]] = mapped_column(JSON, default=list)
    trigger: Mapped[str] = mapped_column(String(12), default="manual", server_default="manual")    # manual schedule
    quality: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tasks: Mapped[list[Task]] = relationship(cascade="all, delete-orphan", order_by="Task.started_at")


class Task(TenantOwned, Base):
    __tablename__ = "tasks"
    id: Mapped[uuid.UUID] = pk()
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    source_name: Mapped[str] = mapped_column(String(160), default="")
    task_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    connector: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    records: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Collection(TenantOwned, Base):
    __tablename__ = "collections"
    id: Mapped[uuid.UUID] = pk()
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    profile: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)      # what was found, to notice changes
    screenshot_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class DataRecord(TenantOwned, Base):
    __tablename__ = "data_records"
    id: Mapped[uuid.UUID] = pk()
    collection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("collections.id", ondelete="CASCADE"))
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    source_url: Mapped[str] = mapped_column(String(1000))
    competitor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    record_type: Mapped[str] = mapped_column(String(30))
    fields: Mapped[dict[str, Any]] = mapped_column(JSON)
    raw_storage_key: Mapped[str] = mapped_column(String(500))
    screenshot_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(32))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ProcessedRecord(TenantOwned, Base):
    __tablename__ = "processed_records"
    id: Mapped[uuid.UUID] = pk()
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    raw_record_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_records.id", ondelete="CASCADE"))
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)
    competitor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    record_type: Mapped[str] = mapped_column(String(30))
    entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    entity: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    variant: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    observed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metrics: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    availability: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    clean_text: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source_url: Mapped[str] = mapped_column(String(1000), default="")


class Entity(TenantOwned, Base):
    """Something a project follows over time, under one stable name."""
    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("project_id", "entity_type", "name"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(300))
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Observation(TenantOwned, Base):
    """One measured value: the common ground of charts, alerts and analyses, whatever the market."""
    __tablename__ = "observations"
    __table_args__ = (Index("ix_observations_lookup", "project_id", "metric", "observed_at"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    processed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("processed_records.id", ondelete="CASCADE"), index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"), index=True)
    variant: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    competitor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    metric: Mapped[str] = mapped_column(String(40))
    value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    text_value: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FxRate(TenantOwned, Base):
    """1 unit of base = rate units of quote. Imported or downloaded by each organisation."""
    __tablename__ = "fx_rates"
    __table_args__ = (UniqueConstraint("organisation_id", "day", "base", "quote"),)
    id: Mapped[uuid.UUID] = pk()
    day: Mapped[date] = mapped_column(Date)
    base: Mapped[str] = mapped_column(String(3))
    quote: Mapped[str] = mapped_column(String(3))
    rate: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(120))


report_results = Table(
    "report_analysis_results", Base.metadata,
    Column("report_id", ForeignKey("reports.id", ondelete="CASCADE"), primary_key=True),
    Column("analysis_result_id", ForeignKey("analysis_results.id", ondelete="CASCADE"), primary_key=True),
)


class AnalysisResult(TenantOwned, Base):
    __tablename__ = "analysis_results"
    id: Mapped[uuid.UUID] = pk()
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project_configs.id"))
    config_version: Mapped[int] = mapped_column(Integer)
    analysis_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Report(TenantOwned, Base):
    __tablename__ = "reports"
    id: Mapped[uuid.UUID] = pk()
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    format: Mapped[str] = mapped_column(String(10))
    storage_key: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    results: Mapped[list[AnalysisResult]] = relationship(secondary=report_results)


# --------------------------------------------------------------------------- agents and language models
class AgentRun(TenantOwned, Base):
    """One piece of work of one agent. `state` lets it continue after an approval or a restart."""
    __tablename__ = "agent_runs"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    agent: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="pending")     # pending running waiting done failed cancelled
    input: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    touched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), default=now, nullable=True)      # last sign of life
    restarts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    steps: Mapped[list[AgentStep]] = relationship(cascade="all, delete-orphan", order_by="AgentStep.position")


class AgentStep(TenantOwned, Base):
    __tablename__ = "agent_steps"
    id: Mapped[uuid.UUID] = pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))                           # step tool llm approval error
    name: Mapped[str] = mapped_column(String(80))
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LlmCall(TenantOwned, Base):
    """What was spent, never what was said."""
    __tablename__ = "llm_calls"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    task: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(80), default="")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20))
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class LlmCache(TenantOwned, Base):
    __tablename__ = "llm_cache"
    __table_args__ = (UniqueConstraint("organisation_id", "key"),)
    id: Mapped[uuid.UUID] = pk()
    key: Mapped[str] = mapped_column(String(64))
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PlanSuggestion(TenantOwned, Base):
    """What the Planner proposed and what the user made of it."""
    __tablename__ = "plan_suggestions"
    id: Mapped[uuid.UUID] = pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    proposed: Mapped[dict[str, Any]] = mapped_column(JSON)
    final: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[str] = mapped_column(String(10), default="medium")
    status: Mapped[str] = mapped_column(String(12), default="proposed")    # proposed accepted edited rejected added


# --------------------------------------------------------------------------- sources: proposals, schedule, changes, keys
class SourceProposal(TenantOwned, Base):
    """An address the Scout found. It is never collected: approving it creates a DataSource."""
    __tablename__ = "source_proposals"
    __table_args__ = (UniqueConstraint("project_id", "url"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(160))
    url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(20))
    competitor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[str] = mapped_column(String(10), default="medium")
    robots: Mapped[str] = mapped_column(String(10))                         # allowed blocked unsafe
    reachable: Mapped[bool] = mapped_column(default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    title: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(12), default="proposed")     # proposed approved rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Schedule(TenantOwned, Base):
    """When a project collects again. `next_run_at` is also the lock: whoever moves it owns the slot."""
    __tablename__ = "schedules"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), unique=True)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    timezone: Mapped[str] = mapped_column(String(60), default="UTC")
    enabled: Mapped[bool] = mapped_column(default=False)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_result: Mapped[str] = mapped_column(Text, default="")


class PageChange(TenantOwned, Base):
    """The items of a source changed (content), or the page no longer fits its rules (drift)."""
    __tablename__ = "page_changes"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id", ondelete="CASCADE"), index=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    detail: Mapped[str] = mapped_column(Text, default="")
    visual_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)      # share of the screenshot, 0..1
    resolved: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Credential(TenantOwned, Base):
    """A key for an official API: encrypted, and only ever sent to one host."""
    __tablename__ = "credentials"
    __table_args__ = (UniqueConstraint("organisation_id", "name"),)
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(40))
    host: Mapped[str] = mapped_column(String(255))
    secret: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# --------------------------------------------------------------------------- internal documents and questions
class Document(TenantOwned, Base):
    """A file the organisation uploaded. The original stays in object storage until it expires or is deleted."""
    __tablename__ = "documents"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    storage_key: Mapped[str] = mapped_column(String(500))
    size: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="pending")      # pending reading ready failed
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    unit: Mapped[str] = mapped_column(String(10), default="")               # page slide sheet
    redact: Mapped[bool] = mapped_column(default=False)                     # hide personal data in the searchable text
    personal_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class DocumentChunk(TenantOwned, Base):
    __tablename__ = "document_chunks"
    id: Mapped[uuid.UUID] = pk()
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    page: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(120), default="")
    text: Mapped[str] = mapped_column(Text)
    words: Mapped[str] = mapped_column(Text)                                # normalised terms, for search by words
    embedding: Mapped[Optional[list[float]]] = mapped_column(Embedding, nullable=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)


class Conversation(TenantOwned, Base):
    __tablename__ = "conversations"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))      # private to its author
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    messages: Mapped[list[Message]] = relationship(cascade="all, delete-orphan", order_by="Message.created_at")


class Message(TenantOwned, Base):
    """One question and its answer, with the sources as they were at that moment."""
    __tablename__ = "messages"
    id: Mapped[uuid.UUID] = pk()
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(String(12))                        # answered not_found passages failed
    segments: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    citations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    dropped: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# --------------------------------------------------------------------------- dashboards
class Dashboard(TenantOwned, Base):
    __tablename__ = "dashboards"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class DashboardVersion(TenantOwned, Base):
    """Every save is kept, as for project configurations."""
    __tablename__ = "dashboard_versions"
    __table_args__ = (UniqueConstraint("dashboard_id", "version"),)
    id: Mapped[uuid.UUID] = pk()
    dashboard_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# --------------------------------------------------------------------------- alerts, messages, names to compare
class Channel(TenantOwned, Base):
    """Where messages go. The address is encrypted: whoever knows a webhook address can write to it."""
    __tablename__ = "channels"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))                           # email slack teams webhook
    target: Mapped[str] = mapped_column(Text)
    hint: Mapped[str] = mapped_column(String(120))                          # what may be shown of the address
    secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AlertRule(TenantOwned, Base):
    __tablename__ = "alert_rules"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    channel_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(default=True)
    quiet_from: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)      # hours, in the project's time zone
    quiet_to: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Alert(TenantOwned, Base):
    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("rule_id", "execution_id"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    rule_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("alert_rules.id", ondelete="SET NULL"), nullable=True)
    execution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    hits: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deliveries: Mapped[list[Delivery]] = relationship(order_by="Delivery.created_at")


class Delivery(TenantOwned, Base):
    """One message to one channel, tried again until it is accepted or given up."""
    __tablename__ = "deliveries"
    __table_args__ = (Index("ix_deliveries_due", "status", "next_try_at"),)
    id: Mapped[uuid.UUID] = pk()
    channel_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("channels.id", ondelete="SET NULL"), nullable=True)
    alert_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"), index=True, nullable=True)
    message: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="pending")      # pending sent failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_try_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MatchReview(TenantOwned, Base):
    """Two names that look alike. `name_a` is kept if a person says they are the same."""
    __tablename__ = "match_reviews"
    __table_args__ = (UniqueConstraint("project_id", "entity_type", "name_a", "name_b"),)
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    name_a: Mapped[str] = mapped_column(String(300))
    name_b: Mapped[str] = mapped_column(String(300))
    score: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="pending")      # pending same different
    opinion: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)      # of the AI: same different unsure
    opinion_reason: Mapped[str] = mapped_column(String(300), default="")
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
