"""Pydantic models for authenticated notification APIs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    """Safe, customer-facing notification representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    message: str
    notification_type: str
    is_read: bool
    created_at: datetime


class UnreadNotificationCount(BaseModel):
    unread_count: int


class ReadAllNotificationsResult(BaseModel):
    updated_count: int
