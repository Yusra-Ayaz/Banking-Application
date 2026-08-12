"""Authenticated in-app notification endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from src.app.api.routes.auth import CurrentUser
from src.app.database.session import get_db_session
from src.app.models.notification import Notification
from src.app.schemas.notification import NotificationRead, ReadAllNotificationsResult, UnreadNotificationCount

router = APIRouter(prefix="/notifications", tags=["notifications"])
DatabaseSession = Annotated[Session, Depends(get_db_session)]


def get_notification_or_404(notification_id: uuid.UUID, user_id: uuid.UUID, db: Session) -> Notification:
    notification = db.scalar(
        select(Notification).where(Notification.id == notification_id, Notification.user_id == user_id)
    )
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return notification


@router.get("", response_model=list[NotificationRead])
def list_notifications(user: CurrentUser, db: DatabaseSession) -> list[Notification]:
    """List the authenticated customer's notifications, newest first."""
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        )
    )


@router.get("/unread-count", response_model=UnreadNotificationCount)
def unread_notification_count(user: CurrentUser, db: DatabaseSession) -> UnreadNotificationCount:
    count = db.scalar(
        select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    )
    return UnreadNotificationCount(unread_count=count or 0)


@router.patch("/read-all", response_model=ReadAllNotificationsResult)
def mark_all_notifications_read(user: CurrentUser, db: DatabaseSession) -> ReadAllNotificationsResult:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return ReadAllNotificationsResult(updated_count=result.rowcount or 0)


@router.patch("/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(notification_id: uuid.UUID, user: CurrentUser, db: DatabaseSession) -> Notification:
    notification = get_notification_or_404(notification_id, user.id, db)
    if not notification.is_read:
        notification.is_read = True
        db.commit()
        db.refresh(notification)
    return notification
