"""Password hashing and JWT issuance/verification.

Uses ``bcrypt`` directly rather than passlib — passlib's bcrypt backend has
had real version-compatibility breakage with recent bcrypt releases (it
probes ``bcrypt.__about__.__version__``, which newer bcrypt versions removed).
One well-understood dependency doing exactly one job beats a compatibility
shim on top of it.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from configs.settings import get_settings


def hash_password(password: str) -> str:
    """One-way bcrypt hash. Never store or log the plaintext password."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(subject: str, extra_claims: dict[str, Any] | None = None) -> str:
    """Issue a signed JWT. ``subject`` is the user's email (the standard
    ``sub`` claim) — the token proves identity, not authorization; role
    checks happen server-side against the database on every request
    (see api/dependencies.py's require_admin), not by trusting a role
    embedded in the token.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload = {"sub": subject, "iat": now, "exp": expire, **(extra_claims or {})}
    return jwt.encode(
        payload, settings.secret_key.get_secret_value(), algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT. Raises jwt.PyJWTError (expired, malformed,
    bad signature) — callers (api/dependencies.py) translate that into a
    401, not a 500; an invalid token is a normal, expected client error.
    """
    settings = get_settings()
    return jwt.decode(
        token, settings.secret_key.get_secret_value(), algorithms=[settings.jwt_algorithm]
    )
