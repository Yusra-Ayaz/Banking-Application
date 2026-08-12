"""Authenticated transaction history and atomic transfer endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from src.app.api.routes.auth import CurrentUser, get_current_user
from src.app.database.session import get_db_session
from src.app.models.account import Account
from src.app.models.transaction import Transaction
from src.app.models.user import User
from src.app.schemas.transaction import TransactionCreate, TransactionRead, TransactionUpdate
from src.app.services.transfers import execute_transfer

router = APIRouter(tags=["transactions"])
DatabaseSession = Annotated[Session, Depends(get_db_session)]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0)]


def get_transaction_or_404(transaction_id: uuid.UUID, db: Session) -> Transaction:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction


def generate_transaction_reference() -> str:
    return f"TXN-{uuid.uuid4().hex.upper()}"


def _owned_account_ids(user: User):
    return select(Account.id).where(Account.user_id == user.id)


@router.get("/transactions", response_model=list[TransactionRead])
def list_transactions(db: DatabaseSession, current_user: CurrentUser, limit: PageLimit = 50, offset: PageOffset = 0) -> list[Transaction]:
    """List only transactions where the customer owns the sender or recipient account."""
    owned = _owned_account_ids(current_user)
    statement = select(Transaction).where(or_(Transaction.sender_account_id.in_(owned), Transaction.recipient_account_id.in_(owned)))
    return list(db.scalars(statement.order_by(Transaction.created_at.desc(), Transaction.id.desc()).offset(offset).limit(limit)))


@router.get("/transactions/{transaction_id}", response_model=TransactionRead)
def get_transaction(transaction_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser) -> Transaction:
    transaction = get_transaction_or_404(transaction_id, db)
    owned = set(db.scalars(_owned_account_ids(current_user)))
    if transaction.sender_account_id not in owned and transaction.recipient_account_id not in owned:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction


@router.get("/accounts/{account_id}/transactions", response_model=list[TransactionRead])
def list_account_transactions(account_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser, limit: PageLimit = 50, offset: PageOffset = 0) -> list[Transaction]:
    account = db.get(Account, account_id)
    if account is None or account.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    statement = select(Transaction).where(or_(Transaction.sender_account_id == account_id, Transaction.recipient_account_id == account_id))
    return list(db.scalars(statement.order_by(Transaction.created_at.desc(), Transaction.id.desc()).offset(offset).limit(limit)))


@router.post("/transactions", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionCreate, db: DatabaseSession, current_user: CurrentUser) -> Transaction:
    """Create one fully atomic transfer after validating sender ownership and balances."""
    return execute_transfer(payload, db, current_user)


@router.patch("/transactions/{transaction_id}", response_model=TransactionRead)
def update_transaction(transaction_id: uuid.UUID, payload: TransactionUpdate, db: DatabaseSession, current_user: CurrentUser) -> Transaction:
    transaction = get_transaction(transaction_id, db, current_user)
    transaction.description = payload.description
    db.commit(); db.refresh(transaction)
    return transaction
