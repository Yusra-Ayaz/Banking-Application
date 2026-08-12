"""Focused Users API tests using the PostgreSQL-backed route functions directly."""

from __future__ import annotations

import uuid

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from src.app.api.routes.users import create_user, delete_user, get_user, list_users, update_user
from src.app.database.session import SessionLocal
from src.app.models.user import User
from src.app.schemas.user import UserCreate, UserUpdate


def test_user_crud_and_error_handling() -> None:
    """Exercise Users routes without changing any pre-existing user records."""
    db = SessionLocal()
    email = f"phase3-{uuid.uuid4()}@example.test"
    created_id: uuid.UUID | None = None
    actor = User(email=f"phase3-actor-{uuid.uuid4()}@example.test", full_name="Phase Three Actor")
    db.add(actor)
    db.commit()
    try:
        created = create_user(UserCreate(email=email, full_name="Phase Three User"), db, actor)
        created_id = created.id
        assert created.email == email
        assert list_users(actor) == [actor]
        assert get_user(actor.id, actor).id == actor.id

        updated = update_user(
            actor.id,
            UserUpdate(full_name="Updated Phase Three User", is_active=False),
            db, actor,
        )
        assert updated.full_name == "Updated Phase Three User"
        assert not updated.is_active

        with pytest.raises(HTTPException) as duplicate_error:
            create_user(UserCreate(email=email, full_name="Duplicate"), db, actor)
        assert duplicate_error.value.status_code == 409

        with pytest.raises(HTTPException) as not_found_error:
            get_user(uuid.uuid4(), actor)
        assert not_found_error.value.status_code == 404

        assert delete_user(created.id, db, created).status_code == 204
        created_id = None
    finally:
        if created_id is not None:
            user = db.get(User, created_id)
            if user is not None:
                db.delete(user)
                db.commit()
        persisted_actor = db.get(User, actor.id)
        if persisted_actor is not None:
            db.delete(persisted_actor)
            db.commit()
        db.close()


def test_user_request_validation() -> None:
    """Reject blank or malformed request values before database access."""
    with pytest.raises(ValidationError):
        UserCreate(email="not-an-email", full_name="Valid Name")
    with pytest.raises(ValidationError):
        UserCreate(email="   ", full_name="Valid Name")
    with pytest.raises(ValidationError):
        UserCreate(email="valid@example.test", full_name="   ")
    with pytest.raises(ValidationError):
        UserUpdate(email=None)
    with pytest.raises(ValidationError):
        UserUpdate()
