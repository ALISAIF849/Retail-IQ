"""Unit tests for api.core.security — pure crypto/JWT logic, no DB needed."""

import time

import jwt
import pytest

from api.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_password_is_not_the_plaintext():
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed != "correct-horse-battery-staple"
    assert hashed.startswith("$2b$")  # bcrypt hash prefix


def test_verify_password_accepts_correct_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("correct-horse-battery-staple", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("wrong-password", hashed) is False


def test_same_password_hashes_differently_each_time():
    # bcrypt salts every hash independently — two hashes of the same
    # password must never be equal, or the salt isn't doing its job.
    assert hash_password("same-password") != hash_password("same-password")


def test_create_and_decode_access_token_round_trip():
    token = create_access_token(subject="user@example.com")
    payload = decode_access_token(token)
    assert payload["sub"] == "user@example.com"
    assert "exp" in payload
    assert "iat" in payload


def test_create_access_token_includes_extra_claims():
    token = create_access_token(subject="user@example.com", extra_claims={"role": "admin"})
    payload = decode_access_token(token)
    assert payload["role"] == "admin"


def test_decode_access_token_rejects_tampered_token():
    token = create_access_token(subject="user@example.com")
    tampered = token[:-4] + "abcd"
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tampered)


def test_decode_access_token_rejects_expired_token(monkeypatch):
    from configs.settings import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)  # already expired
    token = create_access_token(subject="user@example.com")

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_tokens_for_different_subjects_are_different():
    token_a = create_access_token(subject="a@example.com")
    time.sleep(0.001)
    token_b = create_access_token(subject="b@example.com")
    assert token_a != token_b
