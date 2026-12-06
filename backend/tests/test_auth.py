from datetime import UTC, datetime, timedelta

import pytest
from app.core.config import settings
from app.services.auth import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from jose import jwt


def test_hash_password_returns_bcrypt_hash():
    hashed = hash_password("secret123")
    assert hashed.startswith("$2")
    assert hashed != "secret123"


def test_verify_password_positive():
    hashed = hash_password("password")
    assert verify_password("password", hashed) is True


def test_verify_password_negative_wrong_password():
    hashed = hash_password("password")
    assert verify_password("wrong", hashed) is False


def test_verify_password_negative_invalid_hash():
    from passlib.exc import UnknownHashError

    with pytest.raises(UnknownHashError):
        verify_password("password", "not-a-hash")


def test_access_token_roundtrip_positive():
    token = create_access_token(42)
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["type"] == "access"
    assert "jti" not in payload


def test_decode_access_token_rejects_wrong_secret():
    token = create_access_token(1)
    forged = jwt.encode(
        {"sub": "1", "type": "access", "exp": datetime.now(UTC) + timedelta(hours=1)},
        "wrong-secret",
        algorithm="HS256",
    )
    assert decode_access_token(forged) is None
    assert decode_access_token(token) is not None


def test_refresh_token_roundtrip_positive():
    token = create_refresh_token(7, "jti-abc")
    payload = decode_refresh_token(token)
    assert payload is not None
    assert payload["sub"] == "7"
    assert payload["type"] == "refresh"
    assert payload["jti"] == "jti-abc"


def test_decode_refresh_token_rejects_access_token():
    access = create_access_token(1)
    assert decode_refresh_token(access) is None


def test_decode_access_token_rejects_refresh_token():
    refresh = create_refresh_token(1, "jti-1")
    assert decode_access_token(refresh) is None


def test_decode_access_token_rejects_garbage():
    assert decode_access_token("not-a-token") is None
    assert decode_access_token("") is None


def test_decode_refresh_token_rejects_garbage():
    assert decode_refresh_token("garbage") is None
    assert decode_refresh_token("") is None


def test_expired_access_token_rejected():
    token = jwt.encode(
        {
            "sub": "1",
            "type": "access",
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.USER_JWT_ACCESS_TOKEN_SECRET,
        algorithm="HS256",
    )
    assert decode_access_token(token) is None


def test_expired_refresh_token_rejected():
    token = jwt.encode(
        {
            "sub": "1",
            "type": "refresh",
            "jti": "jti-1",
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.USER_JWT_REFRESH_TOKEN_SECRET,
        algorithm="HS256",
    )
    assert decode_refresh_token(token) is None
