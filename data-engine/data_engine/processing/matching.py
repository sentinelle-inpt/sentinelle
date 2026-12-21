"""Entity matching (owner: M4): the same product written differently by each competitor
gets ONE canonical name, so analytics can compare like with like.

    'Galaxy S26 128 Go' / 'Samsung Galaxy S26 (128 Go)' / 'Galaxy S26'  ->  'Samsung Galaxy S26'
    'iPhone 17'  vs  'iPhone 17 Pro'  ->  kept apart (different models)
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

BRANDS = {"samsung", "apple", "xiaomi", "google", "oneplus", "huawei", "oppo", "honor", "realme",
          "vivo", "motorola", "nokia", "sony", "lenovo", "hp", "dell", "asus", "acer", "msi"}
MATCH_THRESHOLD = 95          # fuzz.ratio on the brand-less key; raise it if unrelated items merge


def model_key(name: str) -> str:
    """Lower-case name without brand, storage, colours in brackets or punctuation."""
    s = (name or "").lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b\d+\s*(go|gb|to|tb)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(t for t in s.split() if t not in BRANDS)


def same_model(a: str, b: str) -> bool:
    """Keys match when they are nearly identical AND carry the same numbers (Tab S10 is not Tab S11)."""
    return re.findall(r"\d+", a) == re.findall(r"\d+", b) and fuzz.ratio(a, b) >= MATCH_THRESHOLD


def display_name(name: str) -> str:
    s = re.sub(r"\(.*?\)", " ", name or "")
    s = re.sub(r"\b\d+\s*(go|gb|to|tb)\b", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" -,")


def canonical_names(names: list[str]) -> dict[str, str]:
    """Map each original name to the canonical name of its group."""
    groups: list[dict] = []                               # {"key": str, "names": [..]}
    for n in names:
        key = model_key(n)
        if not key:
            continue
        for g in groups:
            if same_model(key, g["key"]):
                g["names"].append(n)
                break
        else:
            groups.append({"key": key, "names": [n]})
    mapping: dict[str, str] = {}
    for g in groups:
        # the most complete variant (usually the one with the brand) names the group
        best = max((display_name(n) for n in g["names"]), key=lambda s: (len(s.split()), len(s)))
        for n in g["names"]:
            mapping[n] = best
    return mapping
