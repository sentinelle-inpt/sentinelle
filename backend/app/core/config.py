"""Typed settings, read from environment variables (documented in .env.example)."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

WEAK_SECRETS = ("change-me", "dev-only", "local-dev", "replace-with", "test-secret")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(frozen=True, extra="ignore", populate_by_name=True,
                                      hide_input_in_errors=True)       # an error message must never print a secret

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./sentinelle.db"
    jwt_secret: str = Field(default="dev-only-secret-change-me-0123456789abcdef", min_length=32, repr=False)
    jwt_minutes: int = Field(default=720, alias="JWT_EXPIRE_MINUTES", gt=0)
    broker_url: str = Field(default="redis://localhost:6379/0", alias="CELERY_BROKER_URL", repr=False)
    # Eager mode = no Redis/worker needed: the pipeline runs in a background thread of the API.
    celery_eager: bool = Field(default=False, alias="CELERY_TASK_ALWAYS_EAGER")
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://127.0.0.1:5173",
                                                    "http://localhost:5183"]
    demo_site_url: str = "http://demo-sites"
    ssrf_allow_hosts: str = ""
    allow_registration: bool = True
    # Encrypts the API keys that users store. Losing it means entering those keys again.
    credentials_key: str = Field(default="", repr=False)
    search_api_key: str = Field(default="", alias="BRAVE_SEARCH_API_KEY", repr=False)     # empty: no web search
    smtp_host: str = ""                                       # empty: no e-mail
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = Field(default="", repr=False)
    smtp_from: str = "sentinelle@localhost"
    smtp_tls: bool = True
    agent_max_cost_usd: float = Field(default=1.0, ge=0)      # spending cap of a single agent run

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split(cls, v: object) -> object:
        return [x.strip() for x in v.split(",") if x.strip()] if isinstance(v, str) else v

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @model_validator(mode="after")
    def _production_is_safe(self) -> Settings:
        if self.app_env != "production":
            return self
        problems = []
        if any(w in self.jwt_secret for w in WEAK_SECRETS):
            problems.append("JWT_SECRET is a default or example value")
        if len(self.credentials_key) < 32 or any(w in self.credentials_key for w in WEAK_SECRETS):
            problems.append("CREDENTIALS_KEY is missing, short or an example value")
        if self.is_sqlite:
            problems.append("DATABASE_URL must be PostgreSQL")
        if self.celery_eager:
            problems.append("CELERY_TASK_ALWAYS_EAGER is for development only")
        if self.ssrf_allow_hosts.strip():
            problems.append("SSRF_ALLOW_HOSTS must be empty")
        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS must list exact origins")
        if problems:
            raise ValueError("unsafe production settings: " + "; ".join(problems))
        return self


settings = Settings()
