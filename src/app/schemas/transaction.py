"""Pydantic models for the Transactions API."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

CurrencyCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z]{3}$")]
TransferAmount = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
TransactionReference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
TransactionDescription = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class TransactionCreate(BaseModel):
    """Request body for an immediate account-to-account transfer."""

    model_config = ConfigDict(extra="forbid")

    sender_account_id: uuid.UUID
    recipient_account_id: uuid.UUID
    amount: TransferAmount
    currency: CurrencyCode
    reference: TransactionReference | None = None
    description: TransactionDescription | None = None

    @model_validator(mode="after")
    def require_distinct_accounts(self) -> TransactionCreate:
        if self.sender_account_id == self.recipient_account_id:
            raise ValueError("sender and recipient accounts must be different")
        return self


class TransactionUpdate(BaseModel):
    """Request body for safe, non-financial transaction metadata changes."""

    model_config = ConfigDict(extra="forbid")

    description: TransactionDescription | None = None

    @model_validator(mode="after")
    def require_update(self) -> TransactionUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class TransactionRead(BaseModel):
    """Public representation of a recorded transfer."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sender_account_id: uuid.UUID
    recipient_account_id: uuid.UUID
    amount: Decimal
    currency: str
    status: str
    reference: str | None
    description: str | None
    created_at: datetime
    completed_at: datetime | None
