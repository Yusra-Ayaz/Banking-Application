"""Notification creation helpers used by existing wallet workflows."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from src.app.models.notification import Notification


def _money(amount: Decimal, currency: str) -> str:
    return f"{currency} {amount:,.2f}"


def create_transfer_notifications(
    db: Session,
    *,
    transaction_id: uuid.UUID,
    sender_user_id: uuid.UUID,
    recipient_user_id: uuid.UUID,
    amount: Decimal,
    currency: str,
    recipient_account_number: str,
) -> None:
    """Create idempotent transfer activity notices in the current DB transaction."""
    amount_text = _money(amount, currency)
    recipient_suffix = recipient_account_number[-4:]
    notices = [
        {
            "user_id": sender_user_id,
            "transaction_id": transaction_id,
            "title": "Transfer complete",
            "message": f"You sent {amount_text} to account ending in {recipient_suffix}.",
            "notification_type": "transfer_sent",
        }
    ]
    if recipient_user_id != sender_user_id:
        notices.append(
            {
                "user_id": recipient_user_id,
                "transaction_id": transaction_id,
                "title": "Money received",
                "message": f"You received {amount_text} in account ending in {recipient_suffix}.",
                "notification_type": "transfer_received",
            }
        )
    for notice in notices:
        db.execute(insert(Notification).values(**notice).on_conflict_do_nothing())


def create_profile_update_notification(db: Session, user_id: uuid.UUID) -> None:
    """Add an activity notice after a meaningful self-service profile update."""
    db.add(
        Notification(
            user_id=user_id,
            title="Profile updated",
            message="Your personal details were updated successfully.",
            notification_type="profile_updated",
        )
    )
