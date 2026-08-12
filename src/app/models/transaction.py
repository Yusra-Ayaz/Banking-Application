"""Money-transfer transaction persistence model."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.app.database.session import Base


class Transaction(Base):
    """An immutable record of a transfer between two distinct accounts."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_transactions_amount_positive"),
        CheckConstraint("sender_account_id <> recipient_account_id", name="ck_transactions_distinct_accounts"),
        CheckConstraint("char_length(currency) = 3", name="ck_transactions_currency_code"),
        Index("ix_transactions_sender_created_at", "sender_account_id", "created_at"),
        Index("ix_transactions_recipient_created_at", "recipient_account_id", "created_at"),
        Index("ix_transactions_status_created_at", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sender_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False)
    recipient_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", server_default="pending")
    reference: Mapped[str | None] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sender_account: Mapped["Account"] = relationship(back_populates="outgoing_transactions", foreign_keys=[sender_account_id])
    recipient_account: Mapped["Account"] = relationship(back_populates="incoming_transactions", foreign_keys=[recipient_account_id])
