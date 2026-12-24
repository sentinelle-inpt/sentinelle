"""What a user wants to be told about."""
from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import KEY

AlertKind = Literal["price_change", "threshold", "new_item", "out_of_stock", "news_spike", "bad_tone"]


class AlertSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: AlertKind
    metric: str = Field(default="price", pattern=KEY)
    direction: Literal["down", "up", "any"] = "any"                 # price_change
    percent: float = Field(default=5, ge=0.1, le=1000)              # price_change: smaller moves are ignored
    op: Literal["below", "above"] = "below"                         # threshold
    value: Optional[float] = None                                   # threshold; bad_tone: from -1 to 1
    competitors: list[str] = Field(default_factory=list, max_length=50)      # empty = all
    entities: list[str] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _complete(self) -> AlertSpec:
        if self.kind == "threshold" and self.value is None:
            raise ValueError("a threshold needs a value")
        return self


class Hit(BaseModel):
    text: str
    competitor: Optional[str] = None
    entity: Optional[str] = None
    source_url: str = ""
    raw_record_id: Optional[UUID] = None
