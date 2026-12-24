"""Finds common personal data by its written form. It helps people to notice; it does not prove that a text is anonymous."""
from __future__ import annotations

import re

PATTERNS = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b"),
    "card": re.compile(r"\b\d(?:[ -]?\d){12,18}\b"),
    "phone": re.compile(r"(?<![\w.])(?:\+|00)\d{1,3}[ .-]?(?:\(0\))?\d(?:[ .-]?\d){7,10}\b|(?<![\w.,])0[1-9](?:[ .-]?\d{2}){4}(?![\w])"),
    "national_id": re.compile(r"(?i:\b(?:CIN|CNIE|carte nationale)\b[^\w\n]{0,4}(?:n[°o]\s*)?)([A-Z]{1,2}\d{5,6})\b"),
}


def _luhn(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()][::-1]
    return 13 <= len(digits) <= 19 and sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(digits)) % 10 == 0


def redact(text: str) -> tuple[str, dict[str, int]]:
    """Text with each finding replaced by its kind, and how many of each were found."""
    found: dict[str, int] = {}
    for kind, pattern in PATTERNS.items():
        def hide(m: re.Match[str], kind: str = kind) -> str:
            if kind == "card" and not _luhn(m.group()):
                return m.group()
            found[kind] = found.get(kind, 0) + 1
            return m.group().replace(m.group(1), f"[{kind}]") if m.re.groups else f"[{kind}]"
        text = pattern.sub(hide, text)
    return text, found


def find_personal_data(text: str) -> dict[str, int]:
    return redact(text)[1]
