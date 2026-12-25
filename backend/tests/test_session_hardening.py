import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "test_db")
os.environ.setdefault("JWT_SECRET", "test-secret-with-at-least-32-bytes")

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException

from auth import create_access_token, get_current_user_optional
from deps import limiter
from models import PasswordResetConfirm, UserUpdate
import routes.auth as auth_routes
import routes.users as user_routes

limiter.enabled = False
TEST_SECRET = "test-secret-with-at-least-32-bytes"


class _Request:
    def __init__(self, token=None):
        self.cookies = {"il_token": token} if token else {}
        self.headers = {}


class _Response:
    def __init__(self):
        self.cookies = {}

    def set_cookie(self, key, value, **kwargs):
        self.cookies[key] = value


class _Users:
    def __init__(self, doc):
        self.doc = doc
        self.updates = []

    async def find_one(self, query, projection=None):
        if "email" in query:
            excluded_id = query.get("id", {}).get("$ne")
            if self.doc.get("email") == query["email"] and self.doc.get("id") != excluded_id:
                return dict(self.doc)
            return None
        if "id" in query and query["id"] == self.doc.get("id"):
            return dict(self.doc)
        return None

    async def update_one(self, query, update):
        self.updates.append(update)
        self.doc.update(update.get("$set", {}))
        for key, value in update.get("$inc", {}).items():
            self.doc[key] = self.doc.get(key, 0) + value


class _PasswordResets:
    def __init__(self, record):
        self.record = record
        self.deleted = []

    async def find_one(self, query):
        if self.record and self.record["token"] == query["token"] and not self.record.get("used"):
            return dict(self.record)
        return None

    async def delete_one(self, query):
        self.deleted.append(query)
        if self.record and self.record["token"] == query["token"]:
            self.record = None


def _user(role="user"):
    return {
        "id": "user-1",
        "email": "old@example.com",
        "role": role,
        "status": "validated",
        "passwordHash": "hash",
        "firstName": "Test",
    }


def _profile_user():
    return {
        "id": "user-1",
        "email": "old@example.com",
        "role": "user",
        "status": "validated",
    }


def _token(user, version=0, include_version=True):
    token = create_access_token(
        user["id"], user["email"], user["role"], token_version=version,
    )
    if include_version:
        return token
    payload = jwt.decode(token, TEST_SECRET, algorithms=["HS256"])
    payload.pop("tv", None)
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


def _profile_db(monkeypatch):
    doc = _user()
    doc["tokenVersion"] = 2
    users = _Users(doc)
    monkeypatch.setattr(user_routes, "db", SimpleNamespace(users=users))
    return users


@pytest.fixture(autouse=True)
def _profile_password_mocks(monkeypatch):
    monkeypatch.setattr(
        user_routes, "verify_password",
        lambda plain, hashed: plain == "current-password" and hashed == "hash",
    )
    monkeypatch.setattr(user_routes, "hash_password", lambda _: "new-hash")


def test_access_token_contains_token_version(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    payload = jwt.decode(_token(_user(), version=4), TEST_SECRET, algorithms=["HS256"])
    assert payload["tv"] == 4


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["user", "donateur"])
async def test_deleted_account_token_is_rejected(monkeypatch, role):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    user = _user(role)
    user["deletedAt"] = datetime.now(timezone.utc).isoformat()
    db = SimpleNamespace(users=_Users(user))
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(db=db))
    assert await get_current_user_optional(_Request(_token(user))) is None


@pytest.mark.asyncio
async def test_token_version_mismatch_is_rejected(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    user = _user()
    user["tokenVersion"] = 2
    db = SimpleNamespace(users=_Users(user))
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(db=db))
    assert await get_current_user_optional(_Request(_token(user, version=1))) is None


@pytest.mark.asyncio
async def test_matching_token_version_is_accepted(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    user = _user()
    user["tokenVersion"] = 2
    db = SimpleNamespace(users=_Users(user))
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(db=db))
    result = await get_current_user_optional(_Request(_token(user, version=2)))
    assert result["id"] == user["id"]
    assert "passwordHash" not in result


@pytest.mark.asyncio
async def test_legacy_token_without_version_is_accepted(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    user = _user()
    db = SimpleNamespace(users=_Users(user))
    monkeypatch.setitem(sys.modules, "server", SimpleNamespace(db=db))
    result = await get_current_user_optional(_Request(_token(user, include_version=False)))
    assert result["id"] == user["id"]


@pytest.mark.asyncio
async def test_reset_password_increments_token_version(monkeypatch):
    user = _user()
    user["tokenVersion"] = 4
    users = _Users(user)
    resets = _PasswordResets({
        "token": "reset-token",
        "userId": user["id"],
        "expiresAt": datetime.now(timezone.utc) + timedelta(hours=1),
        "used": False,
    })
    db = SimpleNamespace(users=users, password_resets=resets)
    monkeypatch.setattr(auth_routes, "db", db)
    monkeypatch.setattr(auth_routes, "hash_password", lambda _: "new-hash")

    async def fake_build_email(*args, **kwargs):
        return "html", "subject"

    monkeypatch.setattr(auth_routes, "build_email", fake_build_email)

    async def fake_send_email(**kwargs):
        return None

    monkeypatch.setattr(auth_routes, "send_email", fake_send_email)
    result = await auth_routes.reset_password(
        _Request(), PasswordResetConfirm(token="reset-token", newPassword="new-password"),
    )
    await asyncio.sleep(0)
    assert result["ok"] is True
    assert users.updates[0]["$inc"] == {"tokenVersion": 1}
    assert users.doc["tokenVersion"] == 5
    assert resets.deleted == [{"token": "reset-token"}]


@pytest.mark.asyncio
@pytest.mark.parametrize("data", [
    {"email": "new@example.com"},
    {"password": "new-password"},
])
async def test_sensitive_profile_update_requires_current_password(monkeypatch, data):
    users = _profile_db(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        await user_routes.update_me(UserUpdate(**data), _Response(), _profile_user())
    assert exc.value.status_code == 403
    assert users.updates == []


@pytest.mark.asyncio
async def test_sensitive_profile_update_rejects_wrong_current_password(monkeypatch):
    users = _profile_db(monkeypatch)
    body = UserUpdate(email="new@example.com", currentPassword="wrong")
    with pytest.raises(HTTPException) as exc:
        await user_routes.update_me(body, _Response(), _profile_user())
    assert exc.value.status_code == 403
    assert users.updates == []


@pytest.mark.asyncio
async def test_email_change_with_current_password_succeeds(monkeypatch):
    users = _profile_db(monkeypatch)
    body = UserUpdate(email="new@example.com", currentPassword="current-password")
    result = await user_routes.update_me(body, _Response(), _profile_user())
    assert result["email"] == "new@example.com"
    assert users.updates == [{"$set": {"email": "new@example.com"}}]
    assert "currentPassword" not in users.doc


@pytest.mark.asyncio
async def test_non_sensitive_profile_update_needs_no_current_password(monkeypatch):
    users = _profile_db(monkeypatch)
    result = await user_routes.update_me(UserUpdate(firstName="New"), _Response(), _profile_user())
    assert result["firstName"] == "New"
    assert users.updates == [{"$set": {"firstName": "New"}}]


@pytest.mark.asyncio
async def test_password_change_rotates_session_and_token_version(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    users = _profile_db(monkeypatch)
    response = _Response()
    body = UserUpdate(password="new-password", currentPassword="current-password")
    result = await user_routes.update_me(body, response, _profile_user())
    assert result["id"] == "user-1"
    assert users.doc["tokenVersion"] == 3
    assert users.updates[0]["$inc"] == {"tokenVersion": 1}
    assert "currentPassword" not in users.doc
    payload = jwt.decode(response.cookies["il_token"], TEST_SECRET, algorithms=["HS256"])
    assert payload["tv"] == 3
