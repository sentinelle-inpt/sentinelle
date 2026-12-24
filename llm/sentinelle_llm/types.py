"""Vocabulary shared by every provider."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
Task = Literal["plan", "extract", "analyse", "write", "chat", "classify"]
TASKS: tuple[Task, ...] = ("plan", "extract", "analyse", "write", "chat", "classify")


class LLMError(RuntimeError):
    """Something the user can be told about. `retryable`: the same request may work later."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class LLMDisabled(LLMError):
    pass


class BudgetExceeded(LLMError):
    pass


class InvalidOutput(LLMError):
    """The model answered, but not in the requested form."""


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0

    def __add__(self, o: Usage) -> Usage:
        return Usage(self.input_tokens + o.input_tokens, self.output_tokens + o.output_tokens,
                     self.cached_tokens + o.cached_tokens)


@dataclass(frozen=True)
class LLMRequest:
    system: str
    user: str
    max_tokens: int = 16_000
    effort: Literal["low", "medium", "high"] = "medium"
    temperature: float | None = None            # only sent to providers and models that accept it
    prompt_version: str = ""


@dataclass(frozen=True)
class Passage:
    """Something that may be cited: a document passage or a collected record."""
    id: str
    text: str
    title: str = ""


@dataclass(frozen=True)
class Segment:
    text: str
    cites: tuple[str, ...] = ()                 # passage ids


@dataclass(frozen=True)
class Raw:
    """What a provider returns: text, plus citations when it supports them natively."""
    text: str
    usage: Usage
    model: str
    segments: tuple[Segment, ...] = ()


@dataclass(frozen=True)
class CallRecord:
    task: str
    provider: str
    model: str
    prompt_version: str
    usage: Usage
    cost_usd: float | None                      # None: the price of this model is not known
    duration_ms: int
    status: Literal["ok", "invalid", "error", "cached"]
    error: str = ""


@dataclass
class Result(Generic[T]):
    value: T
    calls: list[CallRecord] = field(default_factory=list)


class Provider(Protocol):
    name: str

    def structured(self, model: str, req: LLMRequest, schema: type[BaseModel]) -> Raw: ...

    def cited(self, model: str, req: LLMRequest, passages: list[Passage]) -> Raw: ...


class Embedder(Protocol):
    name: str
    model: str

    def embed(self, texts: list[str], kind: Literal["document", "query"]) -> list[list[float]]: ...


def json_schema(schema: type[BaseModel]) -> dict[str, Any]:
    return schema.model_json_schema()
