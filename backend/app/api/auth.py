"""Authentication: register (creates the user's default workspace), login, me."""
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.db import get_db
from ..core.security import create_token, current_user, hash_password, verify_password
from ..core.tenancy import set_tenant
from ..models import Membership, Organisation, User, Workspace, WorkspaceMember
from ..schemas import RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def create_account(db: Session, user: User, org_name: str) -> Workspace:
    """A new user gets an organisation of their own, with one workspace, and owns both."""
    org = Organisation(id=uuid4(), name=org_name[:160])
    set_tenant(db, org.id, user.id)
    db.add_all([user, org])
    db.flush()
    ws = Workspace(name=f"{org_name}'s workspace"[:120], type="individual")
    db.add_all([Membership(user_id=user.id, organisation_id=org.id, role="owner"), ws])
    db.flush()
    db.add(WorkspaceMember(user_id=user.id, workspace_id=ws.id, role="owner"))
    db.flush()
    return ws


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(403, "Registration is closed: ask an administrator for an account")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(id=uuid4(), email=email, full_name=body.full_name, password_hash=hash_password(body.password))
    create_account(db, user, org_name=body.full_name or email)
    db.commit()
    return user


@router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return TokenOut(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
