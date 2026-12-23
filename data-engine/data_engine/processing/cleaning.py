"""Field cleaning (owner: M4): prices, currencies, availability, storage, text."""
from __future__ import annotations

import re
from typing import Any, Optional

CURRENCY_TOKENS = [
    (r"\bmad\b|\bdhs?\b|\bdirhams?\b", "MAD"),
    (r"€|\beur\b|\beuros?\b", "EUR"),
    (r"\$|\busd\b", "USD"),
    (r"£|\bgbp\b", "GBP"),
]

AVAILABILITY = {
    "in_stock": ["en stock", "disponible", "disponibles", "in stock", "available", "oui", "yes", "متوفر", "متاح"],
    "out_of_stock": ["rupture", "épuisé", "épuisée", "epuise", "out of stock", "indisponible", "sold out",
                     "unavailable", "غير متوفر", "غير متاح", "نفد"],
    "on_order": ["sur commande", "on order", "pre-order", "précommande", "precommande"],
    "on_request": ["prix sur demande", "sur demande", "on request"],
}


# "not available", "non disponible", "n'est plus en stock": a negation just before an in-stock wording
_NEGATED = re.compile(r"\b(?:not|no longer|non|pas|plus|never|jamais)\s+(?:currently\s+|actuellement\s+)?"
                      r"(?:available|disponibles?|in stock|en stock)\b")
_THREE_DECIMALS = re.compile(r"\b(?:tnd|kwd|bhd|omr|jod|iqd|lyd|dt)\b", re.I)   # currencies divided in 1000


def _is_thousands(head: str, tail: str, raw: str) -> bool:
    """'1.299' and '1,299' mean 1299 in shops, except '0.999' and three-decimal currencies."""
    return len(tail) == 3 and head not in ("", "0") and not _THREE_DECIMALS.search(raw)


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
    for pattern, code in CURRENCY_TOKENS:
        if re.search(pattern, s):
            return code
    return default


def normalize_availability(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if not s:
        return "unknown"
    negated = bool(_NEGATED.search(s.replace("’", "'")))
    for label in ("on_request", "on_order", "out_of_stock", "in_stock"):   # most specific first
        if label == "in_stock" and negated:
            return "out_of_stock"
        if any(re.search(rf"(?<!\w){re.escape(token)}(?!\w)", s) for token in AVAILABILITY[label]):
            return label
    return "unknown"


def normalize_storage(raw: Any) -> Optional[str]:
    m = re.search(r"(\d+)\s*(go|gb|to|tb)\b", str(raw or "").lower())
    if not m:
        return None
    unit = "GB" if m.group(2) in ("go", "gb") else "TB"
    return f"{m.group(1)} {unit}"


def clean_text(*parts: Any) -> str:
    text = " ".join(str(p) for p in parts if p not in (None, ""))
    return re.sub(r"\s+", " ", text).strip()
