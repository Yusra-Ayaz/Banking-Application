"""Authenticated profile settings tests."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.app.core.security import hash_password
from src.app.database.session import SessionLocal
from src.app.main import app
from src.app.models.user import User


def test_authenticated_profile_load_and_name_update_persists() -> None:
    """A user can update only their own full name through the self-service endpoint."""
    with TestClient(app) as client:
        login = client.post("/auth/login", json={"email": "demo@northstar.com", "password": "Demo@12345"})
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        profile = client.get("/auth/profile", headers=headers)
        assert profile.status_code == 200
        original_name = profile.json()["full_name"]
        try:
            updated = client.patch("/auth/profile", json={"full_name": "Demo User Profile Test"}, headers=headers)
            assert updated.status_code == 200
            assert updated.json()["full_name"] == "Demo User Profile Test"
            refreshed = client.get("/auth/profile", headers=headers)
            assert refreshed.status_code == 200
            assert refreshed.json()["full_name"] == "Demo User Profile Test"
            assert client.get("/auth/profile").status_code == 401
            assert client.patch("/auth/profile", json={"full_name": "   "}, headers=headers).status_code == 422
            assert client.patch("/auth/profile", json={"full_name": "Other", "user_id": "not-authoritative"}, headers=headers).status_code == 422
        finally:
            client.patch("/auth/profile", json={"full_name": original_name}, headers=headers)


def test_profile_endpoint_is_scoped_to_the_authenticated_user() -> None:
    """A token can read and edit only the user represented by that token."""
    suffix = uuid.uuid4().hex
    db = SessionLocal()
    first_user = User(
        email=f"phase9-first-{suffix}@example.test",
        full_name="Phase Nine First",
        password_hash=hash_password("Testing@123"),
    )
    second_user = User(
        email=f"phase9-second-{suffix}@example.test",
        full_name="Phase Nine Second",
        password_hash=hash_password("Testing@123"),
    )
    db.add_all([first_user, second_user])
    db.commit()
    first_id, second_id = str(first_user.id), str(second_user.id)

    try:
        with TestClient(app) as client:
            first_login = client.post("/auth/login", json={"email": first_user.email, "password": "Testing@123"})
            second_login = client.post("/auth/login", json={"email": second_user.email, "password": "Testing@123"})
            assert first_login.status_code == 200
            assert second_login.status_code == 200
            first_headers = {"Authorization": f"Bearer {first_login.json()['access_token']}"}
            second_headers = {"Authorization": f"Bearer {second_login.json()['access_token']}"}

            first_profile = client.get("/auth/profile", headers=first_headers)
            assert first_profile.status_code == 200
            assert first_profile.json()["id"] == first_id
            assert first_profile.json()["id"] != second_id

            updated = client.patch(
                "/auth/profile",
                json={"full_name": "Phase Nine First Updated"},
                headers=first_headers,
            )
            assert updated.status_code == 200
            assert updated.json()["id"] == first_id
            assert client.get("/auth/profile", headers=second_headers).json()["full_name"] == "Phase Nine Second"
    finally:
        db.execute(delete(User).where(User.id.in_([first_user.id, second_user.id])))
        db.commit()
        db.close()
