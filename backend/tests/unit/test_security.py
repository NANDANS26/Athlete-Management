"""
Unit tests for cryptographic functions, password hashing, and JWT tokens.
"""

from datetime import timedelta
import pytest
from backend.app.core.security import (
    hash_password,
    verify_password,
    hash_token,
    create_access_token,
    create_refresh_token,
    decode_token,
)


def test_password_hashing():
    pwd = "SecureAthletePassword123!"
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False


def test_token_digest_hashing():
    token = "some_random_jwt_token_string"
    digest1 = hash_token(token)
    digest2 = hash_token(token)
    assert digest1 == digest2
    assert len(digest1) == 64  # SHA-256 hex string


def test_access_token_creation_and_decoding():
    subject = "123e4567-e89b-12d3-a456-426614174000"
    roles = ["athlete"]
    token = create_access_token(subject=subject, roles=roles)

    payload = decode_token(token)
    assert payload["sub"] == subject
    assert payload["roles"] == roles
    assert payload["type"] == "access"
    assert "exp" in payload


def test_refresh_token_creation_and_expiration():
    subject = "123e4567-e89b-12d3-a456-426614174000"
    token, expire_dt = create_refresh_token(subject=subject, expires_delta=timedelta(days=1))

    payload = decode_token(token)
    assert payload["sub"] == subject
    assert payload["type"] == "refresh"


def test_tampered_token_rejection():
    token = create_access_token(subject="user123", roles=["athlete"])
    tampered_token = token[:-5] + "abcde"
    with pytest.raises(ValueError, match="Invalid token signature"):
        decode_token(tampered_token)


def test_expired_token_rejection():
    token = create_access_token(
        subject="user123",
        roles=["athlete"],
        expires_delta=timedelta(seconds=-10),  # Expired in past
    )
    with pytest.raises(ValueError, match="Token has expired"):
        decode_token(token)
