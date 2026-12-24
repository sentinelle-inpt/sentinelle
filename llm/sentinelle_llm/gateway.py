"""Every model call goes through Gateway: model choice, spending cap, rate limit, cache, validation, record."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import deque
from collections.abc import Callable
from functools import partial
from typing import Any, Protocol, TypeVar

import openai
from pydantic import BaseModel, ValidationError

from .providers.anthropic import AnthropicProvider
from .providers.chat_json import AzureProvider, GeminiProvider, NvidiaProvider, OllamaProvider, OpenAIProvider
from .settings import LLMSettings
from .types import (BudgetExceeded, CallRecord, InvalidOutput, LLMDisabled, LLMError, LLMRequest, Passage, Provider, Raw,
                    Segment, Task, Usage)

T = TypeVar("T", bound=BaseModel)
ATTEMPTS = 2                                    # one correction after an invalid answer


class Ledger(Protocol):
    """Where the backend keeps spending and cached answers. One ledger = one organisation."""

    def spent_this_month(self) -> float: ...
    def record(self, call: CallRecord) -> None: ...
    def cached(self, key: str) -> dict[str, Any] | None: ...
    def store(self, key: str, value: dict[str, Any]) -> None: ...


class NullLedger:
    def __init__(self) -> None:
        self.calls: list[CallRecord] = []
        self.cache: dict[str, dict[str, Any]] = {}

    def spent_this_month(self) -> float:
        return sum(c.cost_usd or 0 for c in self.calls)

    def record(self, call: CallRecord) -> None:
        self.calls.append(call)

    def cached(self, key: str) -> dict[str, Any] | None:
        return self.cache.get(key)

    def store(self, key: str, value: dict[str, Any]) -> None:
        self.cache[key] = value


class RateLimit:
    """At most N calls in any 60 seconds, for this process."""

    def __init__(self, per_minute: int) -> None:
        self.n, self.times, self.lock = per_minute, deque[float](), threading.Lock()

    def take(self) -> None:
        with self.lock:
            now = time.monotonic()
            while self.times and now - self.times[0] > 60:
                self.times.popleft()
            if len(self.times) >= self.n:
                raise LLMError("Too many AI requests in one minute. Try again shortly.", retryable=True)
            self.times.append(now)


_limits: dict[int, RateLimit] = {}


def build_provider(name: str, s: LLMSettings) -> Provider:
    if name == "anthropic":
        return AnthropicProvider(s.anthropic_api_key.get_secret_value(), s.timeout_seconds)
    if name == "openai":
        if not s.openai_api_key.get_secret_value():
            raise LLMDisabled("OPENAI_API_KEY is not set.")
        return OpenAIProvider(openai.OpenAI(api_key=s.openai_api_key.get_secret_value(), timeout=s.timeout_seconds))
    if name == "gemini":
        if not s.gemini_api_key.get_secret_value():
            raise LLMDisabled("GEMINI_API_KEY is not set.")
        return GeminiProvider(openai.OpenAI(api_key=s.gemini_api_key.get_secret_value(), base_url=GeminiProvider.url,
                                            timeout=s.timeout_seconds))
    if name == "nvidia":
        if not s.nvidia_api_key.get_secret_value():
            raise LLMDisabled("NVIDIA_API_KEY is not set.")
        return NvidiaProvider(openai.OpenAI(api_key=s.nvidia_api_key.get_secret_value(), base_url=NvidiaProvider.url,
                                            timeout=s.timeout_seconds))
    if name == "azure":
        if not s.azure_api_key.get_secret_value() or not s.azure_endpoint:
            raise LLMDisabled("AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT are both needed.")
        return AzureProvider(openai.AzureOpenAI(api_key=s.azure_api_key.get_secret_value(), azure_endpoint=s.azure_endpoint,
                                                api_version=s.azure_api_version, timeout=s.timeout_seconds))
    if name == "ollama":
        return OllamaProvider(s.ollama_url, s.timeout_seconds)
    raise LLMDisabled(f"Unknown LLM provider '{name}'.")


class Gateway:
    def __init__(self, settings: LLMSettings, ledger: Ledger | None = None, *,
                 providers: dict[str, Provider] | None = None, budget_usd: float | None = None,
                 allowed_providers: set[str] | None = None,
                 on_call: Callable[[CallRecord], None] | None = None) -> None:
        self.settings, self.ledger = settings, ledger or NullLedger()
        self.providers = dict(providers or {})
        self.budget = settings.monthly_budget_usd if budget_usd is None else budget_usd
        self.allowed, self.on_call = allowed_providers, on_call

    # ------------------------------------------------------------------ public
    def structured(self, task: Task, req: LLMRequest, schema: type[T]) -> T:
        """An answer validated by `schema`. An invalid answer is sent back once with the errors."""
        provider, model = self._choose(task)
        key = self._key("structured", provider, model, req, schema.model_json_schema())
        if (hit := self.ledger.cached(key)) is not None:
            self._record(task, provider, model, req, Usage(), 0, "cached")
            return schema.model_validate(hit)
        ask, problem = req, ""
        for _ in range(ATTEMPTS):
            try:
                raw = self._call(task, provider, model, ask, partial(_structured, model, ask, schema))
                value = schema.model_validate_json(raw.text)
            except (ValidationError, InvalidOutput) as e:
                problem = _explain(e)
                ask = LLMRequest(req.system, f"{req.user}\n\nYour previous answer was not valid:\n{problem}\nAnswer again, "
                                 "respecting the schema.", req.max_tokens, req.effort, req.temperature, req.prompt_version)
                continue
            self.ledger.store(key, value.model_dump(mode="json"))
            return value
        raise InvalidOutput(f"The model did not give a usable answer after {ATTEMPTS} attempts: {problem[:300]}")

    def cited(self, task: Task, req: LLMRequest, passages: list[Passage]) -> list[Segment]:
        """Text in pieces, each with the passages that support it. Never cached: sources change."""
        if not passages:
            raise ValueError("a cited answer needs passages")
        provider, model = self._choose(task)
        return list(self._call(task, provider, model, req, lambda p: p.cited(model, req, passages)).segments)

    # ------------------------------------------------------------------ inside
    def _choose(self, task: Task) -> tuple[str, str]:
        provider, model = self.settings.model_for(task)
        if self.allowed is not None and provider not in self.allowed:
            raise LLMDisabled(f"This organisation does not allow its data to be sent to '{provider}'.")
        return provider, model

    def _call(self, task: str, provider: str, model: str, req: LLMRequest, fn: Callable[[Provider], Raw]) -> Raw:
        spent = self.ledger.spent_this_month()
        price = self.settings.price(provider, model)
        if spent >= self.budget and price != (0.0, 0.0, 0.0):
            raise BudgetExceeded(f"The AI budget of this month is used up (${spent:.2f} of ${self.budget:.2f}).")
        if price is None:
            raise LLMDisabled(f"The price of {provider}/{model} is unknown, so the budget cannot be enforced. Add it to LLM_PRICES.")
        _limits.setdefault(self.settings.calls_per_minute, RateLimit(self.settings.calls_per_minute)).take()
        if provider not in self.providers:
            self.providers[provider] = build_provider(provider, self.settings)
        started = time.monotonic()
        try:
            raw = fn(self.providers[provider])
        except LLMError as e:
            used = getattr(e, "usage", Usage())
            self._record(task, provider, model, req, used, started, "invalid" if isinstance(e, InvalidOutput) else "error", str(e))
            raise
        self._record(task, provider, model, req, raw.usage, started, "ok")
        return raw

    def _record(self, task: str, provider: str, model: str, req: LLMRequest, usage: Usage, started: float,
                status: Any, error: str = "") -> None:
        price = self.settings.price(provider, model)
        cost = None if price is None else (usage.input_tokens * price[0] + usage.output_tokens * price[1]
                                           + usage.cached_tokens * price[2]) / 1_000_000
        call = CallRecord(task, provider, model, req.prompt_version, usage, cost,
                          int((time.monotonic() - started) * 1000) if started else 0, status, error[:500])
        self.ledger.record(call)
        if self.on_call:
            self.on_call(call)

    @staticmethod
    def _key(kind: str, provider: str, model: str, req: LLMRequest, schema: Any) -> str:
        blob = json.dumps([kind, provider, model, req.system, req.user, req.max_tokens, req.effort, req.temperature, schema],
                          sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()


def _structured(model: str, req: LLMRequest, schema: type[BaseModel], provider: Provider) -> Raw:
    return provider.structured(model, req, schema)


def _explain(e: Exception) -> str:
    if isinstance(e, ValidationError):
        return "\n".join(f"- {'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_input=False)[:10])
    return str(e)
