"""User management endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.app.api.routes.auth import CurrentUser
from src.app.database.session import get_db_session
from src.app.models.user import User
from src.app.schemas.user import UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])
DatabaseSession = Annotated[Session, Depends(get_db_session)]


def get_user_or_404(user_id: uuid.UUID, db: Session) -> User:
    """Return a user or the public not-found response."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


def ensure_email_available(email: str, db: Session, user_id: uuid.UUID | None = None) -> None:
    """Reject an email that belongs to another user before writing."""
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user is not None and existing_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )


@router.get("", response_model=list[UserRead])
def list_users(user: CurrentUser) -> list[User]:
    """Return the authenticated customer's own public profile record."""
    return [user]


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: uuid.UUID, user: CurrentUser) -> User:
    """Get only the authenticated customer's public profile record."""
    if user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: DatabaseSession, user: CurrentUser) -> User:
    """Create a customer record from a validated request without exposing credentials."""
    ensure_email_available(payload.email, db)
    user = User(email=payload.email, full_name=payload.full_name)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        ) from exc
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: uuid.UUID, payload: UserUpdate, db: DatabaseSession, user: CurrentUser) -> User:
    """Update only the authenticated customer's own record."""
    if user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates:
        ensure_email_available(updates["email"], db, user.id)

    for field, value in updates.items():
        setattr(user, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        ) from exc
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: uuid.UUID, db: DatabaseSession, user: CurrentUser) -> Response:
    """Delete only the authenticated customer's own record."""
    if user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
