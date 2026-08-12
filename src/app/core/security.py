"""Password hashing and signed-token helpers for the development authentication flow."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from fastapi import HTTPException, status

from src.app.core.config import get_settings


def hash_password(password: str) -> str:
    """Return a salted scrypt password hash; plaintext is never persisted."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    encode = lambda value: base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")
    return f"scrypt$16384$8$1${encode(salt)}${encode(derived)}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Compare a password to its stored scrypt hash in constant time."""
    if not stored_hash:
        return False
    try:
        algorithm, n, r, p, encoded_salt, encoded_hash = stored_hash.split("$")
        if algorithm != "scrypt":
            return False
        decode = lambda value: base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        candidate = hashlib.scrypt(password.encode("utf-8"), salt=decode(encoded_salt), n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(candidate, decode(encoded_hash))
    except (ValueError, TypeError):
        return False


def _encode(value: dict[str, object]) -> str:
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).decode().rstrip("=")


def _decode(value: str) -> dict[str, object]:
    return json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))


@lru_cache
def _jwt_secret() -> bytes:
    settings = get_settings()
    # A supplied JWT_SECRET is recommended. The generated fallback is safe for a local dev process
    # and invalidates tokens whenever that process restarts.
    return (settings.jwt_secret or secrets.token_urlsafe(48)).encode("utf-8")


def create_access_token(user_id: str) -> tuple[str, int]:
    """Create a short-lived HS256 bearer token for one user."""
    settings = get_settings()
    expires_in = settings.jwt_expire_minutes * 60
    now = datetime.now(timezone.utc)
    header = _encode({"alg": "HS256", "typ": "JWT"})
    payload = _encode({"sub": user_id, "iat": int(now.timestamp()), "exp": int((now + timedelta(seconds=expires_in)).timestamp())})
    signature = hmac.new(_jwt_secret(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{base64.urlsafe_b64encode(signature).decode().rstrip('=')}", expires_in


def decode_access_token(token: str) -> str:
    """Validate a bearer token and return its user UUID subject."""
    try:
        header, payload, signature = token.split(".")
        expected = hmac.new(_jwt_secret(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        data = _decode(payload)
        if not hmac.compare_digest(expected, supplied) or data.get("exp", 0) < datetime.now(timezone.utc).timestamp():
            raise ValueError
        subject = data.get("sub")
        if not isinstance(subject, str):
            raise ValueError
        return subject
    except (ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
