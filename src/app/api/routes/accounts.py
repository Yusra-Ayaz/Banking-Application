"""Authenticated account management endpoints."""

from __future__ import annotations

import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.app.api.routes.auth import CurrentUser, get_current_user
from src.app.database.session import get_db_session
from src.app.models.account import Account
from src.app.models.user import User
from src.app.schemas.account import AccountCreate, AccountRead, AccountUpdate, RecipientAccountRead

router = APIRouter(tags=["accounts"])
DatabaseSession = Annotated[Session, Depends(get_db_session)]


def get_account_or_404(account_id: uuid.UUID, db: Session) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    return account


def generate_account_number() -> str:
    return f"{secrets.randbelow(9_000_000_000_000_000) + 1_000_000_000_000_000:016d}"


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: DatabaseSession, current_user: CurrentUser) -> list[Account]:
    """List only accounts owned by the authenticated customer."""
    return list(db.scalars(select(Account).where(Account.user_id == current_user.id).order_by(Account.created_at, Account.id)))


@router.get("/accounts/recipients", response_model=list[RecipientAccountRead])
def list_recipient_accounts(db: DatabaseSession, current_user: CurrentUser) -> list[Account]:
    """Return only the non-sensitive fields needed to choose an active destination account."""
    return list(db.scalars(select(Account).where(Account.status == "active").order_by(Account.created_at, Account.id)))


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(account_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser) -> Account:
    account = get_account_or_404(account_id, db)
    if account.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    return account


@router.get("/users/{user_id}/accounts", response_model=list[AccountRead])
def list_user_accounts(user_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser) -> list[Account]:
    if user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view these accounts")
    if db.get(User, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return list(db.scalars(select(Account).where(Account.user_id == user_id).order_by(Account.created_at, Account.id)))


@router.post("/accounts", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, db: DatabaseSession, current_user: CurrentUser) -> Account:
    if payload.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to create an account for this user")
    if db.get(User, payload.user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    for _ in range(3):
        account = Account(user_id=payload.user_id, account_number=generate_account_number(), account_type=payload.account_type, currency=payload.currency, balance=payload.balance, status="active")
        db.add(account)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(account)
        return account
    raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to generate a unique account number")


@router.patch("/accounts/{account_id}", response_model=AccountRead)
def update_account(account_id: uuid.UUID, payload: AccountUpdate, db: DatabaseSession, current_user: CurrentUser) -> Account:
    account = get_account(account_id, db, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit(); db.refresh(account)
    return account


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_account(account_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser) -> Response:
    account = get_account(account_id, db, current_user)
    if account.status != "inactive":
        account.status = "inactive"; db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
