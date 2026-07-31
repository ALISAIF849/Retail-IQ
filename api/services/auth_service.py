"""Authentication business logic: registration, login, and token -> user
resolution. api/dependencies.py's get_current_user wraps
get_user_from_token() with the FastAPI Depends() plumbing; the actual logic
lives here so it's callable — and testable — without any HTTP machinery.
"""

from __future__ import annotations

import jwt

from api.core.exceptions import AuthenticationError, DuplicateError
from api.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from api.models.user import AppUser
from api.repositories.user_repository import UserRepository
from api.schemas.auth import UserCreate


class AuthService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    def register(self, data: UserCreate) -> AppUser:
        if self.repository.get_by_email(data.email) is not None:
            raise DuplicateError(f"A user with email {data.email!r} already exists")
        user = AppUser(
            email=data.email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )
        return self.repository.create(user)

    def authenticate(self, email: str, password: str) -> AppUser:
        user = self.repository.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            # Deliberately the same error for "no such user" and "wrong
            # password" — distinguishing them lets an attacker enumerate
            # which emails are registered.
            raise AuthenticationError("Incorrect email or password")
        if not user.is_active:
            raise AuthenticationError("This account has been deactivated")
        return user

    def create_token_for_user(self, user: AppUser) -> str:
        return create_access_token(subject=user.email, extra_claims={"role": user.role})

    def get_user_from_token(self, token: str) -> AppUser:
        try:
            payload = decode_access_token(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid or expired token") from exc

        email = payload.get("sub")
        if email is None:
            raise AuthenticationError("Invalid token payload")

        user = self.repository.get_by_email(email)
        if user is None or not user.is_active:
            raise AuthenticationError("User not found or inactive")
        return user
