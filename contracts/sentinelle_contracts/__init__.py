"""Sentinelle shared contracts.

Every part of the platform talks to the others ONLY through these models:

    backend (P1)  --SourceSpec/ProjectConfig-->  acquisition (P3)
    acquisition   --ExtractedRecord----------->  processing (P4)
    processing    --ProcessedRecord----------->  analytics (P5)
    analytics     --AnalysisResult------------>  reporting (P5) and frontend (P2)

Change a model only through a pull request approved by every part that uses it.
"""
from .enums import (AnalysisType, ExecutionStatus, ProjectStatus, RecordType, ReportFormat,
                    SourceType, TaskStatus, TaskType)
from .models import (AcquisitionOutput, AnalysisResult, AnalysisSettings, CollectionSettings,
                     Evidence, ExtractedRecord, Finding, ProcessedRecord, ProcessingOutput,
                     ProjectConfig, QualityReport, SourceSpec, TaskOutcome)
from .url_safety import UnsafeURLError, validate_url

__all__ = [
    "AnalysisType", "ExecutionStatus", "ProjectStatus", "RecordType", "ReportFormat", "SourceType",
    "TaskStatus", "TaskType", "AcquisitionOutput", "AnalysisResult", "AnalysisSettings",
    "CollectionSettings", "Evidence", "ExtractedRecord", "Finding", "ProcessedRecord",
    "ProcessingOutput", "ProjectConfig", "QualityReport", "SourceSpec", "TaskOutcome",
    "UnsafeURLError", "validate_url",
]
