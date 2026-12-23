"""Settings, read from environment variables (see .env.example at the repository root)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./sentinelle.db"))
    jwt_secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", "change-me-in-.env"))
    jwt_minutes: int = field(default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "720")))
    broker_url: str = field(default_factory=lambda: os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"))
    # Eager mode = no Redis/worker needed: the pipeline runs in a background thread of the API.
    celery_eager: bool = field(default_factory=lambda: _bool("CELERY_TASK_ALWAYS_EAGER", False))
    cors_origins: list[str] = field(default_factory=lambda: os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","))
    demo_site_url: str = field(default_factory=lambda: os.getenv("DEMO_SITE_URL", "http://demo-sites"))


settings = Settings()
