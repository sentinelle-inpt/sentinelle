"""Field cleaning (owner: M4): numbers, currencies, quantities, enumerations, dates, text.

Nothing here knows a market. Wordings live in vocabularies.yaml, attributes come from the project's
entity types.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import yaml

from sentinelle_contracts import AttributeSpec, Metric


@lru_cache(maxsize=1)
def vocabularies() -> dict[str, Any]:
    return yaml.safe_load((Path(__file__).parent / "vocabularies.yaml").read_text(encoding="utf-8"))


# "not available", "non disponible", "n'est plus en stock": a negation just before a positive wording
_NEGATION = r"\b(?:not|no longer|non|pas|plus|never|jamais)\s+(?:currently\s+|actuellement\s+)?"


@lru_cache(maxsize=1)
def _three_decimals() -> re.Pattern[str]:
    codes = vocabularies()["three_decimals"]
    words = [c.lower() for c in codes] + [p for c in codes for p in vocabularies()["currencies"].get(c, [])]
    return re.compile("|".join(w if w.startswith("\\b") else rf"\b{w}\b" for w in words), re.I)


def _is_thousands(head: str, tail: str, raw: str) -> bool:
    """'1.299' and '1,299' mean 1299 in shops, except '0.999' and three-decimal currencies."""
    return len(tail) == 3 and head not in ("", "0") and not _three_decimals().search(raw)


def parse_price(raw: Any) -> Optional[float]:
    """'8 999 MAD' -> 8999.0 · '£51.77' -> 51.77 · '1.299,00 €' -> 1299.0 · '' -> None"""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).replace("\u00a0", " ").replace("\u202f", " ")
    m = re.search(r"\d[\d\s.,']*", s)
    if not m:
        return None
    num = re.sub(r"[\s']", "", m.group(0)).rstrip(".,")
    if "," in num and "." in num:                         # 1.299,00 or 1,299.00
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:                                      # 1,299 (thousands) or 12,50 (decimals)
        head, _, tail = num.rpartition(",")
        num = num.replace(",", "") if num.count(",") > 1 or _is_thousands(head, tail, s) else f"{head}.{tail}"
    elif num.count(".") > 1:                              # 1.299.000
        num = num.replace(".", "")
    elif "." in num and _is_thousands(*num.split("."), s):   # 1.299 MAD
        num = num.replace(".", "")
    try:
        return float(num)
    except ValueError:
        return None


def detect_currency(raw: Any, default: Optional[str] = None) -> Optional[str]:
    s = str(raw or "").lower()
    for code, patterns in vocabularies()["currencies"].items():
        if any(re.search(p, s) for p in patterns):
            return code
    return default


def _word(token: str) -> str:
    return rf"(?<!\w){re.escape(token.lower())}(?!\w)"


def normalize_enum(raw: Any, values: dict[str, list[str]], negated: dict[str, str] | None = None) -> str:
    """Label whose wording appears in the text; the first label listed wins. 'unknown' if none does."""
    s = str(raw or "").strip().lower().replace("’", "'")
    if not s:
        return "unknown"
    for label, wordings in values.items():
        opposite = (negated or {}).get(label)
        if opposite and any(re.search(_NEGATION + re.escape(w.lower()), s) for w in wordings):
            return opposite
        if any(re.search(_word(w), s) for w in wordings):
            return label
    return "unknown"


def normalize_availability(raw: Any) -> str:
    v = vocabularies()
    return normalize_enum(raw, v["enums"]["availability"], v["negated"]["availability"])


def _unit_pattern(units: dict[str, str]) -> re.Pattern[str]:
    names = sorted({*units, *units.values()}, key=len, reverse=True)
    return re.compile(rf"(\d+(?:[.,]\d+)?)\s*({'|'.join(re.escape(n) for n in names)})\b", re.I)


def normalize_quantity(raw: Any, units: dict[str, str]) -> Optional[tuple[float, str]]:
    """'128 Go' with {"Go": "GB"} -> (128.0, "GB")"""
    m = _unit_pattern(units).search(str(raw or "")) if units else None
    if not m:
        return None
    lookup = {k.lower(): v for k, v in units.items()} | {v.lower(): v for v in units.values()}
    return float(m.group(1).replace(",", ".")), lookup[m.group(2).lower()]


def strip_quantities(text: str, units: dict[str, str]) -> str:
    return _unit_pattern(units).sub(" ", text) if units else text


def parse_date(raw: Any) -> Optional[datetime]:
    """ISO 8601 or RSS dates. Ambiguous forms such as 03/04/2026 are refused rather than guessed."""
    if not raw:
        return None
    s = str(raw).strip()
    for parser in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            d = parser(s)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
    return None


def clean_text(*parts: Any) -> str:
    text = " ".join(str(p) for p in parts if p not in (None, ""))
    return re.sub(r"\s+", " ", text).strip()


def normalize(raw: Any, spec: AttributeSpec, default_currency: Optional[str] = None) -> tuple[Any, Optional[Metric]]:
    """One raw value -> (clean value for display, measured value if it is a number)."""
    if raw in (None, ""):
        return ("unknown", None) if spec.type == "enum" else (None, None)
    if spec.type in ("money", "number"):
        amount = parse_price(raw)
        if amount is None:
            return None, None
        currency = detect_currency(raw, default_currency) if spec.type == "money" else None
        return amount, Metric(value=amount, currency=currency)
    if spec.type == "quantity":
        found = normalize_quantity(raw, spec.units)
        return (f"{found[0]:g} {found[1]}", Metric(value=found[0], unit=found[1])) if found else (None, None)
    if spec.type == "enum":
        if spec.vocabulary:
            v = vocabularies()
            return normalize_enum(raw, v["enums"].get(spec.vocabulary, {}), v["negated"].get(spec.vocabulary)), None
        return normalize_enum(raw, spec.values), None
    if spec.type == "boolean":
        label = normalize_enum(raw, vocabularies()["booleans"])
        return {"true": True, "false": False}.get(label), None
    if spec.type == "date":
        d = parse_date(raw)
        return (d.date().isoformat() if d else None), None
    return clean_text(raw), None
