"""Exchange rates of the organisation."""
from __future__ import annotations

import csv
import io

import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinelle_contracts import FxRate as Rate

from .. import fx
from ..core.db import get_db
from ..core.security import current_user
from ..models import FxRate, User
from ..schemas import FxImportOut

router = APIRouter(prefix="/api/fx", tags=["exchange rates"])
MAX_BYTES = 2_000_000


def _out(rates: list[Rate]) -> FxImportOut:
    return FxImportOut(imported=len(rates), currencies=sorted({c for r in rates for c in (r.base, r.quote)}))


@router.get("/rates", response_model=list[Rate])
def list_rates(db: Session = Depends(get_db), _: User = Depends(current_user), limit: int = 200):
    rows = db.scalars(select(FxRate).order_by(FxRate.day.desc(), FxRate.base, FxRate.quote).limit(min(limit, 1000)))
    return [Rate(day=r.day, base=r.base, quote=r.quote, rate=r.rate, source=r.source) for r in rows]


@router.post("/import", response_model=FxImportOut)
def import_rates(file: UploadFile, db: Session = Depends(get_db), _: User = Depends(current_user)):
    """CSV with the columns day (2026-12-21), base, quote, rate, source."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 2 MB")
    rates, errors = [], []
    try:
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    except UnicodeDecodeError:
        raise HTTPException(422, "The file must be a UTF-8 CSV") from None
    for n, row in enumerate(rows, start=2):
        try:
            rates.append(Rate.model_validate({k: (row.get(k) or "").strip() for k in ("day", "base", "quote", "rate", "source")}))
        except ValidationError as e:
            errors.append(f"line {n}: {e.errors()[0]['loc'][0]}: {e.errors()[0]['msg']}")
    if errors or not rates:
        raise HTTPException(422, {"message": "Nothing was imported", "errors": errors[:20] or ["the file has no rate"]})
    fx.store_rates(db, rates)
    db.commit()
    return _out(rates)


@router.post("/ecb", response_model=FxImportOut)
def download(db: Session = Depends(get_db), _: User = Depends(current_user)):
    try:
        rates = fx.download_ecb()
    except httpx.HTTPError as e:
        raise HTTPException(502, f"The European Central Bank could not be reached: {type(e).__name__}") from e
    fx.store_rates(db, rates)
    db.commit()
    return _out(rates)
