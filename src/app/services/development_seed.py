"""Idempotent local-development demo wallet seed."""

from decimal import Decimal

from sqlalchemy import select

from src.app.core.security import hash_password
from src.app.database.session import SessionLocal
from src.app.models.account import Account
from src.app.models.user import User


def ensure_demo_wallet() -> None:
    """Ensure the documented demo identity has a hashed password and an active USD account."""
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == "demo@northstar.com"))
        if user is None:
            user = User(email="demo@northstar.com", full_name="Demo User", password_hash=hash_password("Demo@12345"))
            db.add(user)
            db.flush()
        elif not user.password_hash:
            user.password_hash = hash_password("Demo@12345")
        account = db.scalar(select(Account).where(Account.user_id == user.id, Account.currency == "USD"))
        if account is None:
            db.add(Account(user_id=user.id, account_number="1000000099", account_type="checking", currency="USD", balance=Decimal("10000.00"), status="active"))
        db.commit()
    finally:
        db.close()
