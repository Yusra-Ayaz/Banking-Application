"""Authenticated notification and activity-event integration tests."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.app.core.security import hash_password
from src.app.database.session import SessionLocal
from src.app.main import app
from src.app.models.account import Account
from src.app.models.notification import Notification
from src.app.models.transaction import Transaction
from src.app.models.user import User


def test_notifications_are_owned_and_created_for_profile_and_transfer_events() -> None:
    """Exercise notification APIs without retaining test users or activity in PostgreSQL."""
    suffix = uuid.uuid4().hex
    db = SessionLocal()
    sender_user = User(
        email=f"phase10-sender-{suffix}@example.test",
        full_name="Phase Ten Sender",
        password_hash=hash_password("Testing@123"),
    )
    recipient_user = User(
        email=f"phase10-recipient-{suffix}@example.test",
        full_name="Phase Ten Recipient",
        password_hash=hash_password("Testing@123"),
    )
    db.add_all([sender_user, recipient_user])
    db.commit()
    sender = Account(
        user_id=sender_user.id,
        account_number=f"1{suffix[:15]}",
        account_type="checking",
        currency="USD",
        balance=Decimal("100.00"),
        status="active",
    )
    recipient = Account(
        user_id=recipient_user.id,
        account_number=f"2{suffix[:15]}",
        account_type="checking",
        currency="USD",
        balance=Decimal("20.00"),
        status="active",
    )
    db.add_all([sender, recipient])
    db.commit()

    try:
        with TestClient(app) as client:
            sender_login = client.post("/auth/login", json={"email": sender_user.email, "password": "Testing@123"})
            recipient_login = client.post("/auth/login", json={"email": recipient_user.email, "password": "Testing@123"})
            assert sender_login.status_code == recipient_login.status_code == 200
            sender_headers = {"Authorization": f"Bearer {sender_login.json()['access_token']}"}
            recipient_headers = {"Authorization": f"Bearer {recipient_login.json()['access_token']}"}

            assert client.get("/notifications").status_code == 401
            assert client.get("/notifications/unread-count", headers=sender_headers).json() == {"unread_count": 0}

            profile_update = client.patch(
                "/auth/profile", json={"full_name": "Phase Ten Sender Updated"}, headers=sender_headers
            )
            assert profile_update.status_code == 200
            sender_notifications = client.get("/notifications", headers=sender_headers)
            assert sender_notifications.status_code == 200
            profile_notification = sender_notifications.json()[0]
            assert profile_notification["notification_type"] == "profile_updated"
            assert "details were updated" in profile_notification["message"]
            assert client.patch(
                f"/notifications/{profile_notification['id']}/read", headers=sender_headers
            ).json()["is_read"] is True
            assert client.get("/notifications/unread-count", headers=sender_headers).json() == {"unread_count": 0}

            transfer = client.post(
                "/transactions",
                json={
                    "sender_account_id": str(sender.id),
                    "recipient_account_id": str(recipient.id),
                    "amount": "12.50",
                    "currency": "USD",
                    "reference": f"PHASE10-{suffix}",
                },
                headers=sender_headers,
            )
            assert transfer.status_code == 201
            sender_notifications = client.get("/notifications", headers=sender_headers).json()
            sent_notification = next(item for item in sender_notifications if item["notification_type"] == "transfer_sent")
            assert "USD 12.50" in sent_notification["message"]
            recipient_notifications = client.get("/notifications", headers=recipient_headers).json()
            received_notification = next(item for item in recipient_notifications if item["notification_type"] == "transfer_received")
            assert "USD 12.50" in received_notification["message"]
            assert client.get("/notifications/unread-count", headers=sender_headers).json() == {"unread_count": 1}
            assert client.patch(f"/notifications/{received_notification['id']}/read", headers=sender_headers).status_code == 404

            assert client.patch(f"/notifications/{sent_notification['id']}/read", headers=sender_headers).json()["is_read"] is True
            assert client.get("/notifications/unread-count", headers=sender_headers).json() == {"unread_count": 0}
            client.patch("/auth/profile", json={"full_name": "Phase Ten Sender Final"}, headers=sender_headers)
            marked_all = client.patch("/notifications/read-all", headers=sender_headers)
            assert marked_all.status_code == 200
            assert marked_all.json() == {"updated_count": 1}
            assert client.get("/notifications/unread-count", headers=sender_headers).json() == {"unread_count": 0}
    finally:
        account_ids = [sender.id, recipient.id]
        db.execute(delete(Notification).where(Notification.user_id.in_([sender_user.id, recipient_user.id])))
        db.execute(
            delete(Transaction).where(
                Transaction.sender_account_id.in_(account_ids) | Transaction.recipient_account_id.in_(account_ids)
            )
        )
        db.execute(delete(Account).where(Account.id.in_(account_ids)))
        db.execute(delete(User).where(User.id.in_([sender_user.id, recipient_user.id])))
        db.commit()
        db.close()
