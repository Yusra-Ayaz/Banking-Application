"""Focused atomic-transfer tests using the project's PostgreSQL session layer."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import delete

import src.app.models  # noqa: F401 - registers mapped relationship targets
from src.app.api.routes import transactions as transactions_route
from src.app.database.session import SessionLocal
from src.app.models.account import Account
from src.app.models.transaction import Transaction
from src.app.models.user import User
from src.app.schemas.transaction import TransactionCreate, TransactionUpdate


def test_transfer_routes_and_atomic_balance_rules() -> None:
    """Verify transfers commit together and failures leave both balances unchanged."""
    db = SessionLocal()
    suffix = uuid.uuid4().hex
    sender_user = User(email=f"phase5-sender-{suffix}@example.test", full_name="Phase Five Sender")
    recipient_user = User(
        email=f"phase5-recipient-{suffix}@example.test", full_name="Phase Five Recipient"
    )
    inactive_user = User(email=f"phase5-inactive-{suffix}@example.test", full_name="Inactive User")
    db.add_all([sender_user, recipient_user, inactive_user])
    db.commit()

    sender = Account(
        user_id=sender_user.id,
        account_number=f"5{suffix[:15]}",
        account_type="checking",
        currency="USD",
        balance=Decimal("100.00"),
        status="active",
    )
    recipient = Account(
        user_id=recipient_user.id,
        account_number=f"6{suffix[:15]}",
        account_type="savings",
        currency="USD",
        balance=Decimal("20.00"),
        status="active",
    )
    inactive = Account(
        user_id=inactive_user.id,
        account_number=f"7{suffix[:15]}",
        account_type="checking",
        currency="USD",
        balance=Decimal("10.00"),
        status="inactive",
    )
    db.add_all([sender, recipient, inactive])
    db.commit()

    try:
        payload = TransactionCreate(
            sender_account_id=sender.id,
            recipient_account_id=recipient.id,
            amount=Decimal("25.00"),
            currency="USD",
            reference=f"PHASE5-{suffix}",
            description="Transfer test",
        )
        created = transactions_route.create_transaction(payload, db, sender_user)
        assert created.status == "completed"
        assert created.reference == payload.reference
        db.refresh(sender)
        db.refresh(recipient)
        assert sender.balance == Decimal("75.00")
        assert recipient.balance == Decimal("45.00")

        assert created in transactions_route.list_transactions(db, current_user=sender_user)
        assert transactions_route.get_transaction(created.id, db, sender_user).id == created.id
        assert created in transactions_route.list_account_transactions(sender.id, db, current_user=sender_user)
        with pytest.raises(HTTPException) as recipient_history:
            transactions_route.list_account_transactions(recipient.id, db, current_user=sender_user)
        assert recipient_history.value.status_code == 404

        updated = transactions_route.update_transaction(
            created.id, TransactionUpdate(description="Audited transfer"), db, sender_user
        )
        assert updated.description == "Audited transfer"
        with pytest.raises(ValidationError):
            TransactionUpdate(amount=Decimal("1.00"))

        with pytest.raises(HTTPException) as duplicate_reference:
            transactions_route.create_transaction(payload, db, sender_user)
        assert duplicate_reference.value.status_code == 409

        before_sender, before_recipient = sender.balance, recipient.balance
        with pytest.raises(HTTPException) as insufficient_funds:
            transactions_route.create_transaction(
                TransactionCreate(
                    sender_account_id=sender.id,
                    recipient_account_id=recipient.id,
                    amount=Decimal("1000.00"),
                    currency="USD",
                ),
                db, sender_user,
            )
        assert insufficient_funds.value.status_code == 409
        db.refresh(sender)
        db.refresh(recipient)
        assert (sender.balance, recipient.balance) == (before_sender, before_recipient)

        with pytest.raises(HTTPException) as invalid_sender:
            transactions_route.create_transaction(
                TransactionCreate(
                    sender_account_id=uuid.uuid4(),
                    recipient_account_id=recipient.id,
                    amount=Decimal("1.00"),
                    currency="USD",
                ),
                db, sender_user,
            )
        assert invalid_sender.value.status_code == 404

        with pytest.raises(HTTPException) as invalid_recipient:
            transactions_route.create_transaction(
                TransactionCreate(
                    sender_account_id=sender.id,
                    recipient_account_id=uuid.uuid4(),
                    amount=Decimal("1.00"),
                    currency="USD",
                ),
                db, sender_user,
            )
        assert invalid_recipient.value.status_code == 404

        with pytest.raises(HTTPException) as inactive_account:
            transactions_route.create_transaction(
                TransactionCreate(
                    sender_account_id=sender.id,
                    recipient_account_id=inactive.id,
                    amount=Decimal("1.00"),
                    currency="USD",
                ),
                db, sender_user,
            )
        assert inactive_account.value.status_code == 409

        with pytest.raises(HTTPException) as missing_transaction:
            transactions_route.get_transaction(uuid.uuid4(), db, sender_user)
        assert missing_transaction.value.status_code == 404

        with pytest.raises(HTTPException) as missing_account:
            transactions_route.list_account_transactions(uuid.uuid4(), db, current_user=sender_user)
        assert missing_account.value.status_code == 404
    finally:
        account_ids = [sender.id, recipient.id, inactive.id]
        db.execute(
            delete(Transaction).where(
                Transaction.sender_account_id.in_(account_ids)
                | Transaction.recipient_account_id.in_(account_ids)
            )
        )
        db.execute(delete(Account).where(Account.id.in_(account_ids)))
        db.execute(delete(User).where(User.id.in_([sender_user.id, recipient_user.id, inactive_user.id])))
        db.commit()
        db.close()


def test_transaction_request_validation() -> None:
    """Reject invalid transfer amounts, currencies, and account pairings before database access."""
    sender_id, recipient_id = uuid.uuid4(), uuid.uuid4()
    with pytest.raises(ValidationError):
        TransactionCreate(
            sender_account_id=sender_id,
            recipient_account_id=sender_id,
            amount=Decimal("1.00"),
            currency="USD",
        )
    with pytest.raises(ValidationError):
        TransactionCreate(
            sender_account_id=sender_id,
            recipient_account_id=recipient_id,
            amount=Decimal("0"),
            currency="USD",
        )
    with pytest.raises(ValidationError):
        TransactionCreate(
            sender_account_id=sender_id,
            recipient_account_id=recipient_id,
            amount=Decimal("-1.00"),
            currency="USD",
        )
    with pytest.raises(ValidationError):
        TransactionCreate(
            sender_account_id=sender_id,
            recipient_account_id=recipient_id,
            amount=Decimal("1.00"),
            currency="usd",
        )
    with pytest.raises(ValidationError):
        TransactionUpdate()
