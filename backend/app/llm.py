"""Connects the LLM gateway to the database: spending, cache, and each organisation's choices."""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sentinelle_llm import CallRecord, Gateway, LLMSettings

from .models import LlmCache, LlmCall


@lru_cache
def llm_settings() -> LLMSettings:
    return LLMSettings()


def month_start() -> datetime:
    return datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class DbLedger:
    """Commits at once: money already spent must stay recorded when the rest of the work fails."""

    def __init__(self, db: Session, project_id: UUID | None = None, run_id: UUID | None = None) -> None:
        self.db, self.project_id, self.run_id = db, project_id, run_id

    def spent_this_month(self) -> float:
        return float(self.db.scalar(select(func.coalesce(func.sum(LlmCall.cost_usd), 0.0))
                                    .where(LlmCall.created_at >= month_start())) or 0)

    def record(self, call: CallRecord) -> None:
        self.db.add(LlmCall(project_id=self.project_id, run_id=self.run_id, task=call.task, provider=call.provider,
                            model=call.model, prompt_version=call.prompt_version, input_tokens=call.usage.input_tokens,
                            output_tokens=call.usage.output_tokens, cached_tokens=call.usage.cached_tokens,
                            cost_usd=call.cost_usd, duration_ms=call.duration_ms, status=call.status, error=call.error))
        self.db.commit()

    def cached(self, key: str) -> dict[str, Any] | None:
        row = self.db.scalar(select(LlmCache).where(LlmCache.key == key))
        return row.value if row else None

    def store(self, key: str, value: dict[str, Any]) -> None:
        if self.cached(key) is None:
            self.db.add(LlmCache(key=key, value=value))
            self.db.commit()


def gateway(db: Session, project_id: UUID | None = None, run_id: UUID | None = None) -> Gateway:
    return Gateway(llm_settings(), DbLedger(db, project_id, run_id))
