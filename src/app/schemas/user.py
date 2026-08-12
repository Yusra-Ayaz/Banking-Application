"""Pydantic models for the Users API."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator

Email = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=320)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserEmailMixin(BaseModel):
    """Shared email normalization and validation."""

    @field_validator("email", check_fields=False)
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None or not _EMAIL_PATTERN.fullmatch(value):
            raise ValueError("email must be a valid email address")
        return value


class UserCreate(UserEmailMixin):
    """Request body for creating a user."""

    email: Email
    full_name: FullName


class UserUpdate(UserEmailMixin):
    """Request body for updating one or more user fields."""

    email: Email | None = None
    full_name: FullName | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_update(self) -> UserUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class UserRead(BaseModel):
    """Public representation of a user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
