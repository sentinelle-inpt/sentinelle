"""Pages -> passages of a size that can be searched and quoted. A passage never crosses a page."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .parsing import Page

SIZE, OVERLAP = 1_200, 150
STOP = set("the a an and or of to in on for is are was were be with by at from as it this that le la les l un une des du de d et ou en au aux "
           "pour par sur dans est sont que qui ce cette ces avec se ne pas quel quelle quels quelles what which how when where who".split())


@dataclass(frozen=True)
class Chunk:
    page: int
    label: str
    text: str


def _pieces(text: str) -> list[str]:
    """Paragraphs, then sentences, then plain cuts: whatever is needed to stay below SIZE."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n|\n(?=[-•*\d])|(?<=;)\n", text):
        para = re.sub(r"[ \t]+", " ", para).strip()
        for part in [para] if len(para) <= SIZE else re.split(r"(?<=[.!?؟])\s+|\n", para):
            out += [part[i:i + SIZE] for i in range(0, len(part), SIZE)]
    return [p for p in out if p.strip()]


def split(pages: list[Page]) -> list[Chunk]:
    out: list[Chunk] = []
    for page in pages:
        current = ""
        for piece in _pieces(page.text):
            if current and len(current) + len(piece) + 1 > SIZE:
                out.append(Chunk(page.number, page.label, current))
                tail = current[-OVERLAP:]
                current = tail[tail.find(" ") + 1:] if len(tail) + len(piece) < SIZE else ""
            current = f"{current}\n{piece}".strip()
        if current:
            out.append(Chunk(page.number, page.label, current))
    return out


def words(text: str) -> list[str]:
    """Search terms: no accents, no case, no Arabic vowels or article, simple plurals. The same for text and question."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    plain = plain.translate(str.maketrans("أإآىة", "اااية"))
    out = []
    for w in re.findall(r"\w+", plain):
        if w in STOP or (len(w) < 2 and not w.isdigit()):
            continue
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        elif len(w) > 4 and w.isascii() and w[-1] in "sx" and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out
