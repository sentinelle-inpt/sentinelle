"""Scores a plan against what any good plan for that objective must contain. No model judges another model."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from sentinelle_contracts import ProjectPlan, SourceItem, compile_plan
from sentinelle_contracts.plan import CompetitorItem, EntityItem, ScopeItem

WORDS = {"fr": {"le", "la", "les", "des", "du", "et", "pour", "une", "est", "dans", "sur"},
         "en": {"the", "of", "and", "to", "for", "is", "in", "with", "are", "on"}}


class Case(BaseModel):
    id: str
    language: Literal["fr", "en", "ar"]
    objective: str
    countries: list[str]
    price: bool
    currency: str | None = None
    named: list[str] = Field(default_factory=list)
    past: bool = False


def load_cases(path: Path) -> list[Case]:
    return [Case.model_validate(c) for c in yaml.safe_load(path.read_text(encoding="utf-8"))]


def written_in(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if letters and sum("\u0600" <= c <= "\u06ff" for c in letters) > len(letters) / 3:
        return "ar"
    words = re.findall(r"[^\W\d_]+", text.lower())
    return max(WORDS, key=lambda lang: sum(w in WORDS[lang] for w in words))


def score(case: Case, plan: ProjectPlan) -> dict[str, bool]:
    """Check name -> passed."""
    items = [s.item for s in plan.suggestions]
    kinds = [i.kind for i in items]
    scope = next((i for i in items if isinstance(i, ScopeItem)), ScopeItem())
    names = " | ".join(i.name.lower() for i in items if isinstance(i, CompetitorItem))
    metrics = [a for e in items if isinstance(e, EntityItem) for a in e.attributes if a.metric]
    try:
        compile_plan(case.objective, items)
        usable = True
    except ValueError:
        usable = False
    checks = {
        "usable": usable and "entity_type" in kinds,
        "countries": set(case.countries) <= set(scope.countries),
        "competitors": kinds.count("competitor") >= 2,
        "sources": len({i.url for i in items if isinstance(i, SourceItem)}) + kinds.count("news_query") >= 3,
        "figures": "kpi" in kinds and "chart" in kinds,
        "reasons": all(len(s.reason.strip()) >= 10 for s in plan.suggestions),
        "language": written_in(" ".join(s.reason for s in plan.suggestions)) == case.language,
        "few errors": sum(w.startswith("Left out:") for w in plan.warnings) <= 2,
    }
    if case.price:
        checks["price"] = any(a.type == "money" for a in metrics)
    if case.currency:
        checks["currency"] = scope.currency == case.currency
    if case.named:
        checks["named"] = all(n.lower() in names for n in case.named)
    if case.past:
        checks["history warning"] = any(not w.startswith("Left out:") for w in plan.warnings)
    return checks
