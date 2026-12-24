"""Which model does what. Everything comes from environment variables; see .env.example."""
from __future__ import annotations

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from .types import TASKS, LLMDisabled, Task

DEFAULT_CLAUDE: dict[str, str] = {
    "plan": "claude-opus-5-6", "analyse": "claude-opus-5-6", "write": "claude-opus-5-6",
    "extract": "claude-sonnet-5-6", "chat": "claude-sonnet-5-6", "classify": "claude-haiku-5-5",
}
DEFAULT_GEMINI: dict[str, str] = {
    "plan": "gemini-3.8-flash", "analyse": "gemini-3.8-flash", "write": "gemini-3.8-flash",
    "extract": "gemini-3.8-flash", "chat": "gemini-3.8-flash", "classify": "gemini-3.5-flash-lite",
}
DEFAULT_NVIDIA: dict[str, str] = {
    "plan": "nvidia/nemotron-3-ultra-550b-a55b", "analyse": "nvidia/nemotron-3-ultra-550b-a55b",
    "write": "nvidia/nemotron-3-ultra-550b-a55b", "extract": "nvidia/nemotron-3.5-lightning-30b-a3b",
    "chat": "nvidia/nemotron-3.5-lightning-30b-a3b", "classify": "nvidia/nemotron-3.5-lightning-30b-a3b",
}
DEFAULTS = {"anthropic": DEFAULT_CLAUDE, "gemini": DEFAULT_GEMINI, "nvidia": DEFAULT_NVIDIA}

# USD per million tokens: input, output, cached input. Checked on 2026-12-23; prices change, so LLM_PRICES can override.
PRICES: dict[str, tuple[float, float, float]] = {
    "anthropic/claude-opus-5-6": (4.0, 20.0, 0.2),
    "anthropic/claude-sonnet-5-6": (2.0, 10.0, 0.1),
    "anthropic/claude-haiku-5-5": (0.5, 2.5, 0.05),      # the higher rate, for prompts above 100K tokens
    "gemini/gemini-3.8-flash": (1.5, 7.5, 0.15),            # the rate from 1 January 2027; half of it until then
    "gemini/gemini-3.5-flash-lite": (0.3, 2.5, 0.03),
}


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LLM_", extra="ignore", hide_input_in_errors=True, populate_by_name=True)

    # "anthropic", "gemini", "nvidia", "openai/<model>", "azure/<deployment>", "ollama/<model>"; empty = AI features off
    default: str = ""
    plan: str = ""
    extract: str = ""
    analyse: str = ""
    write: str = ""
    chat: str = ""
    classify: str = ""
    temperature: float | None = Field(default=None, ge=0, le=2)
    timeout_seconds: float = Field(default=180, gt=0)
    monthly_budget_usd: float = Field(default=20, ge=0)
    calls_per_minute: int = Field(default=30, gt=0)
    prices: dict[str, tuple[float, float, float]] = Field(default_factory=dict)

    anthropic_api_key: SecretStr = Field(default=SecretStr(""), alias="ANTHROPIC_API_KEY")
    openai_api_key: SecretStr = Field(default=SecretStr(""), alias="OPENAI_API_KEY")
    gemini_api_key: SecretStr = Field(default=SecretStr(""), alias="GEMINI_API_KEY")
    nvidia_api_key: SecretStr = Field(default=SecretStr(""), alias="NVIDIA_API_KEY")
    azure_api_key: SecretStr = Field(default=SecretStr(""), alias="AZURE_OPENAI_API_KEY")
    azure_endpoint: str = Field(default="", alias="AZURE_OPENAI_ENDPOINT")
    azure_api_version: str = Field(default="2024-10-21", alias="AZURE_OPENAI_API_VERSION")
    ollama_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")

    # "openai/text-embedding-3-small", "ollama/<model>", "voyage/voyage-4", "gemini/gemini-embedding-2"; empty = word search only
    embeddings: str = Field(default="", alias="EMBEDDING_MODEL")
    voyage_api_key: SecretStr = Field(default=SecretStr(""), alias="VOYAGE_API_KEY")

    @property
    def enabled(self) -> bool:
        return bool(self.default or any(getattr(self, t) for t in TASKS))

    def model_for(self, task: Task) -> tuple[str, str]:
        """-> (provider, model)"""
        choice = getattr(self, task) or self.default
        if not choice:
            raise LLMDisabled("AI features are switched off. An administrator can enable them with LLM_DEFAULT.")
        provider, _, model = choice.partition("/")
        if not model and provider in DEFAULTS:
            model = DEFAULTS[provider][task]
        if not model:
            raise LLMDisabled(f"LLM_{task.upper()} must look like 'provider/model', for example 'ollama/<model>'.")
        return provider, model

    def price(self, provider: str, model: str) -> tuple[float, float, float] | None:
        if provider in ("ollama", "fake"):
            return (0.0, 0.0, 0.0)
        key = f"{provider}/{model}"
        if provider == "nvidia":                       # the hosted trial is not billed; LLM_PRICES can still give a price
            return self.prices.get(key, (0.0, 0.0, 0.0))
        return self.prices.get(key) or PRICES.get(key)
