"""Authenticated account ownership and real transfer API checks."""

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.app.core.security import hash_password
from src.app.main import app
from src.app.database.session import SessionLocal
from src.app.models.account import Account
from src.app.models.transaction import Transaction
from src.app.models.user import User


def test_authenticated_transfer_is_atomic_and_owner_scoped() -> None:
    """Exercise success and rejected transfer paths without changing retained demo data."""
    suffix = uuid.uuid4().hex
    db = SessionLocal()
    owner = User(email=f"phase8-owner-{suffix}@example.test", full_name="Phase Eight Owner", password_hash=hash_password("Testing@123"))
    other = User(email=f"phase8-other-{suffix}@example.test", full_name="Phase Eight Other", password_hash=hash_password("Testing@123"))
    db.add_all([owner, other]); db.commit()
    sender = Account(user_id=owner.id, account_number=f"8{suffix[:15]}", account_type="checking", currency="USD", balance=Decimal("100.00"), status="active")
    recipient = Account(user_id=other.id, account_number=f"9{suffix[:15]}", account_type="checking", currency="USD", balance=Decimal("20.00"), status="active")
    db.add_all([sender, recipient]); db.commit()
    sender_id, recipient_id = str(sender.id), str(recipient.id)
    try:
        with TestClient(app) as client:
            token_response = client.post("/auth/login", json={"email": owner.email, "password": "Testing@123"})
            assert token_response.status_code == 200
            headers = {"Authorization": f"Bearer {token_response.json()['access_token']}"}

            accounts = client.get("/accounts", headers=headers)
            assert accounts.status_code == 200
            assert [account["id"] for account in accounts.json()] == [sender_id]
            assert client.get(f"/accounts/{recipient_id}", headers=headers).status_code == 404
            assert client.get("/transactions", headers=headers).status_code == 200
            assert client.post("/transactions", json={"sender_account_id": recipient_id, "recipient_account_id": sender_id, "amount": "1.00", "currency": "USD"}, headers=headers).status_code == 403
            assert client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": str(uuid.uuid4()), "amount": "1.00", "currency": "USD"}, headers=headers).status_code == 404
            assert client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": sender_id, "amount": "1.00", "currency": "USD"}, headers=headers).status_code == 422
            assert client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": recipient_id, "amount": "0", "currency": "USD"}, headers=headers).status_code == 422
            assert client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": recipient_id, "amount": "-1.00", "currency": "USD"}, headers=headers).status_code == 422
            assert client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": recipient_id, "amount": "1000.00", "currency": "USD"}, headers=headers).status_code == 409
            assert client.get("/accounts").status_code == 401
            assert client.get("/transactions").status_code == 401
            assert client.get("/users").status_code == 401
            assert client.get(f"/users/{other.id}", headers=headers).status_code == 404
            assert client.get(f"/users/{owner.id}", headers=headers).status_code == 200
            recipient_records = client.get("/accounts/recipients", headers=headers)
            assert recipient_records.status_code == 200
            assert {"user_id", "balance"}.isdisjoint(recipient_records.json()[0])

            transfer = client.post("/transactions", json={"sender_account_id": sender_id, "recipient_account_id": recipient_id, "amount": "12.50", "currency": "USD", "reference": f"PHASE8-{suffix}", "description": "Phase 8 verified transfer"}, headers=headers)
            assert transfer.status_code == 201
            body = transfer.json()
            assert body["status"] == "completed"
            assert body["reference"] == f"PHASE8-{suffix}"
            db.refresh(sender); db.refresh(recipient)
            assert sender.balance == Decimal("87.50")
            assert recipient.balance == Decimal("32.50")
            assert any(item["reference"] == body["reference"] for item in client.get("/transactions", headers=headers).json())
    finally:
        db.execute(delete(Transaction).where((Transaction.sender_account_id == sender.id) | (Transaction.recipient_account_id == recipient.id)))
        db.execute(delete(Account).where(Account.id.in_([sender.id, recipient.id])))
        db.execute(delete(User).where(User.id.in_([owner.id, other.id])))
        db.commit(); db.close()
