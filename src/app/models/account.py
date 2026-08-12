"""Account persistence model."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.app.database.session import Base


class Account(Base):
    """A currency-denominated account owned by a user."""

    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_accounts_balance_nonnegative"),
        CheckConstraint("char_length(currency) = 3", name="ck_accounts_currency_code"),
        Index("ix_accounts_user_id_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    account_number: Mapped[str] = mapped_column(String(34), nullable=False, unique=True)
    account_type: Mapped[str] = mapped_column(String(30), nullable=False, default="checking", server_default="checking")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"), server_default="0")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship(back_populates="accounts")
    outgoing_transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="sender_account", foreign_keys="Transaction.sender_account_id"
    )
    incoming_transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="recipient_account", foreign_keys="Transaction.recipient_account_id"
    )
