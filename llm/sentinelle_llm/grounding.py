"""Checks an answer against the passages it cites. Code decides what a user sees, not the prompt (ADR 0005)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .types import Passage, Segment

NOT_FOUND = "NOT_FOUND"
_NUMBER = re.compile(r"\d+(?:[ \u00a0\u202f.,]\d+)*")
CONNECTOR = 60                                   # "According to the contract, ": short, and without any figure


@dataclass(frozen=True)
class Grounded:
    segments: tuple[Segment, ...]
    dropped: int = 0                             # statements left out because no source supports them

    @property
    def found(self) -> bool:
        return any(s.cites for s in self.segments)


def numbers(text: str) -> set[str]:
    """Figures by their digits: '1 299,00', '1,299.00' and '1299' are the same figure."""
    out = set()
    for n in _NUMBER.findall(unicodedata.normalize("NFKC", text)):
        n = re.sub(r"[.,]0{1,2}$", "", n)
        out.add(re.sub(r"\D", "", n).lstrip("0") or "0")
    return out


def ground(segments: list[Segment], passages: list[Passage]) -> Grounded:
    known = {p.id: p.text + " " + p.title for p in passages}
    if NOT_FOUND in "".join(s.text for s in segments):
        return Grounded(())
    kept: list[Segment] = []
    dropped = 0
    for s in segments:
        cites = tuple(c for c in s.cites if c in known)
        if not s.text.strip():
            kept.append(Segment(s.text))
        elif not cites:
            if len(s.text.strip()) <= CONNECTOR and not numbers(s.text):
                kept.append(Segment(s.text))
            else:
                dropped += 1
        elif numbers(s.text) - set().union(*(numbers(known[c]) for c in cites)):
            dropped += 1                         # a figure that the cited source does not contain
        else:
            kept.append(Segment(s.text, cites))
    out = Grounded(tuple(kept), dropped)
    return out if out.found else Grounded((), dropped)
