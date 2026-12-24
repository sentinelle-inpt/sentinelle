"""Entity matching (owner: M4): the same thing written differently by each competitor gets ONE name,
so analytics can compare like with like. The project's entity type says what is not significant:
words such as brand names, and quantities that make a variant rather than another entity.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from rapidfuzz import fuzz

from .cleaning import strip_quantities


def model_key(name: str, ignore_words: Iterable[str] = (), units: dict[str, str] | None = None) -> str:
    """Lower-case name without ignored words, variant quantities, bracketed text or punctuation."""
    s = strip_quantities(re.sub(r"\(.*?\)", " ", name or ""), units or {}).lower()
    s = re.sub(r"[^\w]+|_", " ", s)
    ignored = {w.lower() for w in ignore_words}
    return " ".join(t for t in s.split() if t not in ignored)


def display_name(name: str, units: dict[str, str] | None = None) -> str:
    s = strip_quantities(re.sub(r"\(.*?\)", " ", name or ""), units or {})
    return re.sub(r"\s+", " ", s).strip(" -,")


def _same(a: str, b: str, threshold: int) -> bool:
    # Different numbers are different models, however similar the text: "Note 14" and "Note 15".
    return re.findall(r"\d+", a) == re.findall(r"\d+", b) and fuzz.ratio(a, b) >= threshold


def canonical_names(names: list[str], *, ignore_words: Iterable[str] = (), units: dict[str, str] | None = None,
                    threshold: int = 95, known: Iterable[str] = ()) -> dict[str, str]:
    """Map each original name to the canonical name of its group. A group that contains an entity already
    known to the project keeps that entity's name, so names stay stable from one run to the next."""
    ignore_words = list(ignore_words)
    groups: list[tuple[str, list[str], str | None]] = [(model_key(k, ignore_words, units), [], k) for k in known]
    for n in names:
        key = model_key(n, ignore_words, units)
        if not key:
            continue
        group = next((g for g in groups if g[0] == key), None) \
            or next((g for g in groups if _same(key, g[0], threshold)), None)
        if group:
            group[1].append(n)
        else:
            groups.append((key, [n], None))
    mapping: dict[str, str] = {}
    for _, members, name in groups:
        if members:
            # the most complete form (usually the one with the brand) names a new group
            best = name or max((display_name(n, units) for n in members), key=lambda s: (len(s.split()), len(s)))
            mapping.update(dict.fromkeys(members, best))
    return mapping


def uncertain_pairs(new: Iterable[str], known: Iterable[str], *, ignore_words: Iterable[str] = (), units: dict[str, str] | None = None,
                    threshold: int = 95, lowest: int = 80) -> list[tuple[str, str, int]]:
    """(known name, new name, likeness): close enough to ask a person, too different to join alone."""
    ignore_words, known = list(ignore_words), list(known)
    keys = {n: model_key(n, ignore_words, units) for n in [*known, *new]}
    out = []
    for i, n in enumerate(names := list(dict.fromkeys(new))):
        for k in [*(k for k in known if k not in names), *names[:i]]:
            a, b = keys[k], keys[n]
            if not a or not b or re.findall(r"\d+", a) != re.findall(r"\d+", b):
                continue
            score = round(max(fuzz.ratio(a, b), fuzz.token_sort_ratio(a, b)))
            if lowest <= score and fuzz.ratio(a, b) < threshold:
                out.append((k, n, score))
    return out
