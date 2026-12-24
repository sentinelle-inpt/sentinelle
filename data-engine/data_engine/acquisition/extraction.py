"""Extraction rules for pages: checking them, trying them on a stored page, and noticing when they stop working.

Rules may be written by a language model that has read an untrusted page. Only plain CSS selectors are accepted:
Crawl4AI also supports computed fields, which evaluate expressions, and those must never come from outside.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_HTML = 2_000_000


class RuleField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    selector: Optional[str] = Field(default=None, max_length=300)      # none: the item itself
    type: Literal["text", "attribute"] = "text"
    attribute: Optional[str] = Field(default=None, pattern=r"^[a-zA-Z][\w:-]{0,60}$")

    @model_validator(mode="after")
    def _complete(self) -> RuleField:
        if (self.type == "attribute") != (self.attribute is not None):
            raise ValueError(f"field '{self.name}': an attribute name goes with type 'attribute', and only with it")
        return self


class PageRules(BaseModel):
    """The safe subset of the Crawl4AI CSS schema."""
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    name: str = Field(default="items", max_length=80)
    base_selector: str = Field(alias="baseSelector", min_length=1, max_length=300)
    fields: list[RuleField] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def _unique(self) -> PageRules:
        names = [f.name for f in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("two fields have the same name")
        return self

    def schema_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True, exclude_none=True)


@dataclass(frozen=True)
class Trial:
    rows: list[dict[str, Any]]
    filled: float                       # share of expected values found, 0..1
    problems: tuple[str, ...] = ()

    @property
    def usable(self) -> bool:
        return bool(self.rows) and not self.problems


def filled_share(rows: list[dict[str, Any]], names: list[str]) -> float:
    total = len(rows) * len(names)
    return sum(1 for r in rows for n in names if r.get(n) not in (None, "")) / total if total else 0.0


def try_rules(rules: PageRules, html: str, required: tuple[str, ...] = ()) -> Trial:
    """Run the rules on a page we already have. No network, no model."""
    from bs4 import BeautifulSoup
    soup, rows = BeautifulSoup(html[:MAX_HTML], "html.parser"), []
    try:
        for item in soup.select(rules.base_selector):
            row: dict[str, Any] = {}
            for f in rules.fields:
                el = item.select_one(f.selector) if f.selector else item
                value: Any = None
                if el is not None:
                    value = el.get(f.attribute) if f.attribute else el.get_text(" ", strip=True)
                row[f.name] = " ".join(value) if isinstance(value, list) else value or None
            rows.append(row)
    except Exception as e:              # soupsieve raises several types for an invalid selector
        return Trial([], 0.0, (f"invalid selector: {e}"[:300],))
    names = [f.name for f in rules.fields]
    problems = [] if rows else ["no item was found on the page"]
    for n in required:
        if n not in names:
            problems.append(f"the required field '{n}' is not extracted")
        elif rows and filled_share(rows, [n]) < 0.5:
            problems.append(f"the required field '{n}' is empty for most items")
    return Trial(rows, filled_share(rows, names), tuple(problems))


def simplify_html(html: str, limit: int = 60_000) -> str:
    """What a model needs to write selectors: structure and short texts, without scripts, styles or images."""
    from bs4 import BeautifulSoup, Comment
    soup = BeautifulSoup(html[:MAX_HTML], "html.parser")
    for tag in soup(["script", "style", "svg", "noscript", "iframe", "link", "meta", "template"]):
        tag.decompose()
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for tag in soup.find_all(True):
        tag.attrs = {k: v if k == "class" else str(v)[:80] for k, v in tag.attrs.items()
                     if k in ("class", "id", "itemprop", "datetime", "content", "title") or k.startswith("data-")}
    return re.sub(r"\s+", " ", str(soup.body or soup))[:limit]


# --------------------------------------------------------------------------- has the page changed?
@dataclass(frozen=True)
class Profile:
    """What a run found on one source; compared with the previous run."""
    items: int
    filled: float
    content_hash: str

    @classmethod
    def of(cls, rows: list[dict[str, Any]]) -> Profile:
        names = sorted({k for r in rows for k in r})
        blob = json.dumps(sorted(json.dumps(r, sort_keys=True, default=str, ensure_ascii=False) for r in rows))
        return cls(len(rows), round(filled_share(rows, names), 4), hashlib.sha256(blob.encode()).hexdigest()[:32])


def drift(before: Profile | None, now: Profile) -> str | None:
    """Why the page layout seems to have changed, or None. A shop that sells fewer items is not drift."""
    if before is None or before.items == 0:
        return None
    if now.items == 0:
        return f"no item was found; the previous run found {before.items}"
    if now.filled < before.filled * 0.6:
        return f"only {now.filled:.0%} of the values were found; the previous run found {before.filled:.0%}"
    return None


def visual_change(before: bytes, after: bytes) -> float | None:
    """Share of the page that looks different, 0..1. Small, grey and tolerant: fonts and noise do not count."""
    import io

    from PIL import Image, ImageChops
    try:
        a, b = (Image.open(io.BytesIO(x)).convert("L") for x in (before, after))
        width, height = 200, max(1, int(200 * max(a.height / a.width, b.height / b.width)))
        frames = []
        for im in (a, b):
            canvas = Image.new("L", (width, height), 255)
            canvas.paste(im.resize((width, max(1, int(width * im.height / im.width)))))
            frames.append(canvas)
        histogram = ImageChops.difference(*frames).histogram()
        return round(sum(histogram[25:]) / (width * height), 4)
    except Exception:                       # an unreadable screenshot is not worth a failed run
        return None
