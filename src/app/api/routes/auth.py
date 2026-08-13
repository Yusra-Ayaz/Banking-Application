"""Development authentication endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from decimal import Decimal
from secrets import randbelow

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from src.app.database.session import get_db_session
from src.app.models.account import Account
from src.app.models.user import User
from src.app.schemas.auth import LoginRequest, ProfileUpdateRequest, RegisterRequest, TokenResponse
from src.app.schemas.user import UserRead
from src.app.services.notifications import create_profile_update_notification

router = APIRouter(prefix="/auth", tags=["authentication"])
DatabaseSession = Annotated[Session, Depends(get_db_session)]
bearer_scheme = HTTPBearer(auto_error=False)
CurrentUser = Annotated[User, Depends(lambda: None)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DatabaseSession,
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = uuid.UUID(decode_access_token(credentials.credentials))
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DatabaseSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token, expires_in = create_access_token(str(user.id))
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DatabaseSession) -> TokenResponse:
    """Create a customer and their empty primary account, then sign them in."""
    email = payload.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(email=email, full_name=payload.full_name, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    # A new account makes the existing wallet dashboard usable without seeding demo data.
    db.add(Account(
        user_id=user.id,
        account_number=f"{randbelow(10**12):012d}",
        account_type="checking",
        currency="USD",
        balance=Decimal("0.00"),
        status="active",
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")
    token, expires_in = create_access_token(str(user.id))
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserRead)
def current_user(user: CurrentUser) -> User:
    return user


@router.get("/profile", response_model=UserRead)
def get_profile(user: CurrentUser) -> User:
    """Return the current authenticated user's profile only."""
    return user


@router.patch("/profile", response_model=UserRead)
def update_profile(payload: ProfileUpdateRequest, user: CurrentUser, db: DatabaseSession) -> User:
    """Update safe profile fields without accepting a user identifier from the client."""
    if user.full_name == payload.full_name:
        return user
    user.full_name = payload.full_name
    create_profile_update_notification(db, user.id)
    db.commit()
    db.refresh(user)
    return user
