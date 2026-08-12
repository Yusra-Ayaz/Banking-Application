"""Pydantic models for the Accounts API."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

AccountType = Literal["checking", "savings", "business"]
AccountStatus = Literal["active", "inactive"]
CurrencyCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z]{3}$")]
InitialBalance = Annotated[Decimal, Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)]


class AccountCreate(BaseModel):
    """Request body for creating an account for an existing user."""

    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    account_type: AccountType = "checking"
    currency: CurrencyCode = "USD"
    balance: InitialBalance = Decimal("0.00")


class AccountUpdate(BaseModel):
    """Request body for safe account lifecycle updates."""

    model_config = ConfigDict(extra="forbid")

    status: AccountStatus | None = None

    @model_validator(mode="after")
    def require_update(self) -> AccountUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class AccountRead(BaseModel):
    """Public representation of an account."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    account_number: str
    account_type: str
    currency: str
    balance: Decimal
    status: str
    created_at: datetime
    updated_at: datetime


class RecipientAccountRead(BaseModel):
    """Minimal destination-account data required to prepare a transfer."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_number: str
    account_type: str
    currency: str
    status: str
