"""Sentinelle shared contracts.

Every part of the platform talks to the others ONLY through these models:

    backend (M1)  --SourceSpec/ProjectConfig-->  acquisition (M3)
    acquisition   --ExtractedRecord----------->  processing (M4)
    processing    --ProcessedRecord----------->  analytics (M5)
    analytics     --AnalysisResult------------>  reporting (M6) and frontend (M2)

Change a model only through a pull request approved by every part that uses it.
"""
from .alerts import AlertSpec, Hit
from .dashboards import DashboardSpec, QueryFilter, SemanticQuery, Widget
from .enums import (AnalysisType, ExecutionStatus, ProjectStatus, RecordType, ReportFormat,
                    SourceType, TaskStatus, TaskType)
from .models import (AcquisitionOutput, AnalysisResult, AnalysisSettings, AttributeSpec, ChartSpec, CollectionSettings,
                     Competitor, DateRange, EntityType, Evidence, ExtractedRecord, Finding, FxRate, Kpi, Metric, NewsQuery,
                     ProcessedRecord, ProcessingOutput, ProjectConfig, QualityReport, ScheduleSpec, SourceSpec, TaskOutcome, generic_entity_type)
from .plan import PlanItem, PlanSuggestion, ProjectPlan, SourceItem, compile_plan, plan_item
from .templates import ProjectTemplate, TemplateSource, load_template, load_templates
from .url_safety import UnsafeURLError, resolve_public, validate_url

__all__ = [
    "AnalysisType", "ExecutionStatus", "ProjectStatus", "RecordType", "ReportFormat", "SourceType",
    "TaskStatus", "TaskType", "AcquisitionOutput", "AnalysisResult", "AnalysisSettings",
    "CollectionSettings", "Evidence", "ExtractedRecord", "Finding", "ProcessedRecord",
    "ProcessingOutput", "ProjectConfig", "QualityReport", "SourceSpec", "TaskOutcome",
    "AttributeSpec", "DateRange", "EntityType", "FxRate", "Metric", "ProjectTemplate", "TemplateSource",
    "generic_entity_type", "load_template", "load_templates",
    "AlertSpec", "Hit", "DashboardSpec", "QueryFilter", "SemanticQuery", "Widget",
    "ChartSpec", "Competitor", "Kpi", "NewsQuery", "ScheduleSpec", "PlanItem", "PlanSuggestion", "ProjectPlan",
    "SourceItem", "compile_plan", "plan_item",
    "UnsafeURLError", "resolve_public", "validate_url",
]
