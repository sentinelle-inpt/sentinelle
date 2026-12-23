"""Password hashing (bcrypt) and JWT authentication."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .tenancy import set_tenant

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def create_token(user_id: UUID) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_minutes)
    return jwt.encode({"sub": str(user_id), "exp": exp}, settings.jwt_secret, algorithm="HS256")


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db),
                 x_organisation_id: UUID | None = Header(None)):
    """Authenticate, then bind the session to one of the user's organisations (the first by default)."""
    from ..models import Membership, User
    try:
        user_id = UUID(jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"}) from None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    set_tenant(db, None, user.id)
    orgs = list(db.scalars(select(Membership.organisation_id).where(Membership.user_id == user.id)
                           .order_by(Membership.created_at)))
    if not orgs or (x_organisation_id and x_organisation_id not in orgs):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You are not a member of this organisation")
    set_tenant(db, x_organisation_id or orgs[0], user.id)
    return user
