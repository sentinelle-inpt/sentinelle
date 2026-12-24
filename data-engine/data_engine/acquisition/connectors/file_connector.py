"""Files uploaded by users: CSV and Excel. Read from object storage, never from the network.

The first row holds the column names. Three columns have a meaning of their own: `observed_on` (ISO date: when the
value was true, which is how past prices are imported), `competitor` and `country`.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date, datetime
from typing import Any

from ...common.storage import Storage
from .base import BaseConnector, FetchResult

MAX_ROWS = 20_000
MAX_UNZIPPED = 100_000_000


def _name(header: Any) -> str:
    return re.sub(r"\W+", "_", str(header or "").strip().lower()).strip("_")


def _value(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return None if v is None or str(v).strip() == "" else v if isinstance(v, (int, float)) else str(v).strip()


def read_table(data: bytes, filename: str) -> list[dict[str, Any]]:
    """Raises ValueError, in words for the user."""
    if filename.lower().endswith(".xlsx"):
        import openpyxl
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise ValueError("this Excel file is too large once opened")
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            rows = [list(r) for _, r in zip(range(MAX_ROWS + 2), book.worksheets[0].iter_rows(values_only=True), strict=False)]
        except (zipfile.BadZipFile, KeyError) as e:
            raise ValueError("this is not a readable Excel file") from e
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
        first = text.split("\n", 1)[0]
        rows = [list(r) for _, r in zip(range(MAX_ROWS + 2), csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count)), strict=False)]
    names = [_name(h) for h in rows[0]] if rows else []
    if not any(names):
        raise ValueError("the first row must hold the column names")
    if len(rows) > MAX_ROWS + 1:
        raise ValueError(f"the file has more than {MAX_ROWS:,} rows")
    out = [{n: _value(v) for n, v in zip(names, r, strict=False) if n} for r in rows[1:]]
    return [r for r in out if any(v is not None for v in r.values())]


class FileConnector(BaseConnector):
    name = "file"

    def __init__(self, storage: Storage, prefix: str) -> None:
        super().__init__(None)
        self.storage, self.prefix = storage, prefix           # files of this project only

    async def fetch(self, url: str, *, extraction_schema: dict | None = None, wait_for: str | None = None,
                    screenshot: bool = False) -> FetchResult:
        if not url.startswith(self.prefix) or ".." in url:
            return FetchResult(url=url, ok=False, error="this file does not belong to the project")
        try:
            data = self.storage.get(url)
            rows = read_table(data, url)
            return FetchResult(url=url, ok=True, html=data.decode("utf-8", "replace") if url.endswith(".csv") else "", items=rows)
        except Exception as e:
            return FetchResult(url=url, ok=False, error=f"{type(e).__name__}: {e}")
