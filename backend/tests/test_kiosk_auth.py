import asyncio

import jwt
import pytest
from fastapi import HTTPException

from auth import (
    ACCESS_TOKEN_MINUTES,
    KIOSK_SESSION_MINUTES,
    create_access_token,
    create_kiosk_token,
    get_donateur_or_validated_user,
    get_validated_user,
    verify_kiosk_password,
)

TEST_SECRET = "test-secret-with-at-least-32-bytes"


def test_verify_kiosk_password():
    assert verify_kiosk_password("correct", "correct")
    assert not verify_kiosk_password("wrong", "correct")
    assert not verify_kiosk_password("correct", None)
    assert not verify_kiosk_password("correct", "")


def test_kiosk_token_has_short_lifetime_and_scope(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    token = create_kiosk_token("kiosk-id", "kiosk@example.com")
    payload = jwt.decode(token, TEST_SECRET, algorithms=["HS256"])

    assert payload["sub"] == "kiosk-id"
    assert payload["role"] == "kiosk"
    assert payload["scope"] == "kiosk"
    assert payload["kvs"] == 0
    assert payload["exp"] - payload["iat"] == KIOSK_SESSION_MINUTES * 60


def test_regular_token_keeps_default_lifetime_and_scope(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    token = create_access_token("user-id", "user@example.com", "user")
    payload = jwt.decode(token, TEST_SECRET, algorithms=["HS256"])

    assert "scope" not in payload
    assert payload["exp"] - payload["iat"] == ACCESS_TOKEN_MINUTES * 60


@pytest.mark.parametrize("dependency", [get_validated_user, get_donateur_or_validated_user])
def test_kiosk_has_no_validated_user_rights(dependency):
    with pytest.raises(HTTPException) as exc:
        asyncio.run(dependency({"role": "kiosk", "status": "validated"}))

    assert exc.value.status_code == 403
