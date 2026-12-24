"""Recorded answers, for tests and CI: no key, no network, same path through the gateway."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from .types import LLMRequest, Passage, Raw, Segment, Usage

Answer = dict[str, Any] | str | Callable[[LLMRequest], Any]


class FakeProvider:
    name = "fake"

    def __init__(self, answers: dict[str, Answer | list[Answer]] | None = None,
                 cite: Callable[[LLMRequest, list[Passage]], list[Segment]] | None = None) -> None:
        self.answers, self.cite = answers or {}, cite
        self.requests: list[LLMRequest] = []

    def structured(self, model: str, req: LLMRequest, schema: type[BaseModel]) -> Raw:
        self.requests.append(req)
        a = self.answers[schema.__name__]
        if isinstance(a, list):
            a = a.pop(0) if len(a) > 1 else a[0]
        a = a(req) if callable(a) else a
        return Raw(a if isinstance(a, str) else json.dumps(a), Usage(1000, 500), model)

    def cited(self, model: str, req: LLMRequest, passages: list[Passage]) -> Raw:
        self.requests.append(req)
        segments = tuple(self.cite(req, passages) if self.cite else [Segment(passages[0].text, (passages[0].id,))])
        return Raw("".join(s.text for s in segments), Usage(1000, 500), model, segments)
