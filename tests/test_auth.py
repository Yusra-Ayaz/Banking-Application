"""End-to-end checks for the development bearer-token login flow."""

from fastapi.testclient import TestClient

from src.app.main import app


def test_demo_login_and_protected_banking_api() -> None:
    """The seeded demo wallet can authenticate while anonymous callers cannot."""
    with TestClient(app) as client:
        valid = client.post("/auth/login", json={"email": "demo@northstar.com", "password": "Demo@12345"})
        assert valid.status_code == 200
        token = valid.json()["access_token"]

        assert client.post("/auth/login", json={"email": "demo@northstar.com", "password": "wrong-password"}).status_code == 401
        assert client.post("/auth/login", json={"email": "missing@example.com", "password": "Demo@12345"}).status_code == 401
        assert client.get("/accounts").status_code == 401

        me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "demo@northstar.com"

        accounts = client.get("/accounts", headers={"Authorization": f"Bearer {token}"})
        assert accounts.status_code == 200
        assert any(account["status"] == "active" and account["currency"] == "USD" for account in accounts.json())
