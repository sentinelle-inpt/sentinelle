"""BaseConnector: the consistent interface the orchestrator relies on (tech-arch §5)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class FetchResult:
    url: str
    ok: bool
    status_code: Optional[int] = None
    html: str = ""
    items: list[dict[str, Any]] = field(default_factory=list)   # structured rows
    screenshot_png: Optional[bytes] = None
    error: Optional[str] = None
    final_url: Optional[str] = None                             # after redirects
    pages: list[FetchResult] = field(default_factory=list)      # multi-page crawl: one result per page


class BaseConnector(ABC):
    name: str = "base"

    def __init__(self, proxy: str | None = None) -> None:
        self.proxy = proxy                  # the egress guard; None only in unit tests

    @abstractmethod
    async def fetch(self, url: str, *, extraction_schema: dict | None = None,
                    wait_for: str | None = None, screenshot: bool = True) -> FetchResult:
        """Fetch one URL and return raw HTML + extracted rows. Must never raise."""

    async def close(self) -> None:  # optional
        return None
