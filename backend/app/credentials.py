"""API keys stored by users: encrypted at rest, bound to one host, never returned by the API or written to a log."""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from .core.config import settings
from .models import Credential


def _box() -> Fernet:
    secret = settings.credentials_key or f"development:{settings.jwt_secret}"       # production requires credentials_key
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))


def lock(value: str) -> str:
    return _box().encrypt(value.encode()).decode()


def open_secret(value: str) -> str | None:
    try:
        return _box().decrypt(value.encode()).decode()
    except InvalidToken:
        return None


def unlocked(db: Session) -> dict[str, tuple[str, str]]:
    """name -> (host, key) for the current organisation. A key that cannot be read is left out: its source then says so."""
    out: dict[str, tuple[str, str]] = {}
    for c in db.scalars(select(Credential)):
        if (key := open_secret(c.secret)) is not None:
            out[c.name] = (c.host, key)
    return out
