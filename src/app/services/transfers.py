"""Atomic banking transfer service."""

from datetime import datetime, timezone
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.app.models.account import Account
from src.app.models.transaction import Transaction
from src.app.models.user import User
from src.app.schemas.transaction import TransactionCreate
from src.app.services.notifications import create_transfer_notifications


def execute_transfer(payload: TransactionCreate, db: Session, actor: User | None = None) -> Transaction:
    """Move money and write its transaction record in one database transaction."""
    try:
        with db.begin_nested():
            account_ids = sorted([payload.sender_account_id, payload.recipient_account_id], key=str)
            locked_accounts = list(db.scalars(select(Account).where(Account.id.in_(account_ids)).order_by(Account.id).with_for_update()))
            accounts = {account.id: account for account in locked_accounts}
            sender, recipient = accounts.get(payload.sender_account_id), accounts.get(payload.recipient_account_id)
            if sender is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sender account not found")
            if recipient is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient account not found")
            if actor is not None and sender.user_id != actor.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to transfer from this account")
            if sender.status != "active" or recipient.status != "active":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Both accounts must be active")
            if sender.currency != payload.currency or recipient.currency != payload.currency:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Transaction currency must match both account currencies")
            if sender.balance < payload.amount:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient sender balance")
            reference = payload.reference or f"TXN-{uuid.uuid4().hex.upper()}"
            if db.scalar(select(Transaction.id).where(Transaction.reference == reference)) is not None:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A transaction with this reference already exists")
            sender.balance -= payload.amount
            recipient.balance += payload.amount
            transaction = Transaction(sender_account_id=sender.id, recipient_account_id=recipient.id, amount=payload.amount, currency=payload.currency, status="completed", reference=reference, description=payload.description, completed_at=datetime.now(timezone.utc))
            db.add(transaction)
            db.flush()
            create_transfer_notifications(
                db,
                transaction_id=transaction.id,
                sender_user_id=sender.user_id,
                recipient_user_id=recipient.user_id,
                amount=transaction.amount,
                currency=transaction.currency,
                recipient_account_number=recipient.account_number,
            )
        db.commit()
        db.refresh(transaction)
        return transaction
    except HTTPException:
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Transaction could not be recorded") from exc
