"""Focused Accounts API tests using PostgreSQL-backed route functions directly."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import src.app.models  # noqa: F401 - registers mapped relationship targets
from src.app.api.routes import accounts as accounts_route
from src.app.database.session import SessionLocal
from src.app.models.user import User
from src.app.schemas.account import AccountCreate, AccountUpdate


def test_account_crud_collision_retry_and_deactivation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise Accounts routes without modifying pre-existing records."""
    db = SessionLocal()
    user = User(email=f"phase4-{uuid.uuid4()}@example.test", full_name="Phase Four User")
    db.add(user)
    db.commit()
    db.refresh(user)
    user_id = user.id

    try:
        created = accounts_route.create_account(
            AccountCreate(
                user_id=user.id,
                account_type="checking",
                currency="USD",
                balance=Decimal("25.00"),
            ),
            db, user,
        )
        assert created.status == "active"
        assert created.balance == Decimal("25.00")
        assert created in accounts_route.list_accounts(db, user)
        assert accounts_route.get_account(created.id, db, user).id == created.id
        assert created in accounts_route.list_user_accounts(user.id, db, user)

        generated_numbers = iter([created.account_number, "9999999999999999"])
        monkeypatch.setattr(accounts_route, "generate_account_number", lambda: next(generated_numbers))
        retried = accounts_route.create_account(AccountCreate(user_id=user.id), db, user)
        assert retried.account_number == "9999999999999999"

        updated = accounts_route.update_account(
            created.id, AccountUpdate(status="inactive"), db, user
        )
        assert updated.status == "inactive"

        assert accounts_route.deactivate_account(retried.id, db, user).status_code == 204
        assert accounts_route.get_account(retried.id, db, user).status == "inactive"

        with pytest.raises(HTTPException) as missing_account:
            accounts_route.get_account(uuid.uuid4(), db, user)
        assert missing_account.value.status_code == 404

        with pytest.raises(HTTPException) as missing_user:
            accounts_route.create_account(AccountCreate(user_id=uuid.uuid4()), db, user)
        assert missing_user.value.status_code == 403

        with pytest.raises(HTTPException) as missing_user_accounts:
            accounts_route.list_user_accounts(uuid.uuid4(), db, user)
        assert missing_user_accounts.value.status_code == 403
    finally:
        temporary_user = db.get(User, user_id)
        if temporary_user is not None:
            db.delete(temporary_user)
            db.commit()
        db.close()


def test_account_request_validation() -> None:
    """Reject unsafe account input before database access."""
    user_id = uuid.uuid4()
    with pytest.raises(ValidationError):
        AccountCreate(user_id=user_id, account_type="cash")
    with pytest.raises(ValidationError):
        AccountCreate(user_id=user_id, currency="usd")
    with pytest.raises(ValidationError):
        AccountCreate(user_id=user_id, balance=Decimal("-0.01"))
    with pytest.raises(ValidationError):
        AccountUpdate(user_id=user_id)
    with pytest.raises(ValidationError):
        AccountUpdate()
