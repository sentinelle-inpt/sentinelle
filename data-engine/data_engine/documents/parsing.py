"""Text of a file, page by page, so that a citation can name the page. Files are untrusted."""
from __future__ import annotations

import io
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePath

MAX_PAGES = 2_000
MAX_TEXT = 20_000_000
MAX_UNZIPPED = 300_000_000


class DocumentError(ValueError):
    """In words for the user."""


@dataclass(frozen=True)
class Page:
    number: int                         # page, slide or sheet; 1 for formats without pages
    text: str
    label: str = ""                     # name of the sheet


@dataclass
class Parsed:
    pages: list[Page]
    unit: str = "page"                  # page slide sheet, or "" when the format has none
    warnings: list[str] = field(default_factory=list)


def _pdf(data: bytes) -> Parsed:
    import pypdf
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentError("this PDF is protected by a password")
        if len(reader.pages) > MAX_PAGES:
            raise DocumentError(f"this PDF has more than {MAX_PAGES:,} pages")
        texts = [p.extract_text() or "" for p in reader.pages]
    except DocumentError:
        raise
    except Exception as e:                                  # pypdf raises many types on damaged files
        raise DocumentError("this PDF is damaged and cannot be read") from e
    out = Parsed([Page(i, t) for i, t in enumerate(texts, 1)])
    empty = sum(1 for t in texts if not t.strip())
    if texts and empty == len(texts):
        raise DocumentError("this PDF holds images only (a scan). Run text recognition (OCR) on it first")
    if empty > 1 and empty > len(texts) * 0.2:
        out.warnings.append(f"{empty} of {len(texts)} pages have no readable text: they may be scans")
    return out


def _table(rows: list[list[object]]) -> str:
    """Each row repeats the column names: a passage cut from the middle of a sheet still makes sense."""
    rows = [r for r in rows if any(c not in (None, "") for c in r)]
    if not rows:
        return ""
    head = [str(c).strip() if c not in (None, "") else f"column {i}" for i, c in enumerate(rows[0], 1)]
    if len(rows) == 1:
        return " | ".join(head)
    return "\n".join("; ".join(f"{h}: {c}" for h, c in zip(head, r, strict=False) if c not in (None, "")) for r in rows[1:])


def _docx(data: bytes) -> Parsed:
    import docx
    from docx.table import Table
    parts = []
    for block in docx.Document(io.BytesIO(data)).iter_inner_content():
        parts.append(_table([[c.text.strip() for c in row.cells] for row in block.rows]) if isinstance(block, Table) else block.text)
    return Parsed([Page(1, "\n".join(parts))], unit="")     # Word decides page breaks when it displays the file


def _pptx(data: bytes) -> Parsed:
    import pptx
    pages = []
    for i, slide in enumerate(pptx.Presentation(io.BytesIO(data)).slides, 1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if shape.has_table:
                parts.append(_table([[c.text for c in r.cells] for r in shape.table.rows]))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            parts.append(slide.notes_slide.notes_text_frame.text)
        pages.append(Page(i, "\n".join(parts)))
    return Parsed(pages, unit="slide")


def _xlsx(data: bytes) -> Parsed:
    import openpyxl
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    return Parsed([Page(i, _table([list(r) for r in ws.iter_rows(values_only=True)]), ws.title)
                   for i, ws in enumerate(book.worksheets, 1)], unit="sheet")


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _csv(data: bytes) -> Parsed:
    import csv
    text = _text(data)
    first = text.split("\n", 1)[0]
    return Parsed([Page(1, _table([list(r) for r in csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count))]))], unit="")


def _html(data: bytes) -> Parsed:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(data, "html.parser")
    for tag in soup.find_all(["script", "style", "noscript", "template"]):
        tag.decompose()
    return Parsed([Page(1, soup.get_text("\n", strip=True))], unit="")


READERS: dict[str, Callable[[bytes], Parsed]] = {".pdf": _pdf, ".docx": _docx, ".pptx": _pptx, ".xlsx": _xlsx, ".csv": _csv, ".html": _html, ".htm": _html,
           ".txt": lambda d: Parsed([Page(1, _text(d))], unit=""), ".md": lambda d: Parsed([Page(1, _text(d))], unit="")}


def parse(data: bytes, filename: str) -> Parsed:
    ext = PurePath(filename).suffix.lower()
    if ext not in READERS:
        raise DocumentError(f"files of type '{ext or 'unknown'}' are not supported. Use: {', '.join(sorted(READERS))}")
    try:
        if ext in (".docx", ".pptx", ".xlsx"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise DocumentError("this file is too large once opened")
        out = READERS[ext](data)
    except DocumentError:
        raise
    except Exception as e:
        raise DocumentError(f"this {ext[1:].upper()} file cannot be read") from e
    out.pages = [Page(p.number, p.text.replace("\x00", ""), p.label) for p in out.pages if p.text.strip()]
    if not out.pages:
        raise DocumentError("no text was found in this file")
    if sum(len(p.text) for p in out.pages) > MAX_TEXT:
        raise DocumentError("this file holds too much text")
    return out
