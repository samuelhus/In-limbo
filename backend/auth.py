"""Auth helpers: password hashing, JWT, dependency for current user."""
from __future__ import annotations
import os
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional
import bcrypt
import jwt
from fastapi import HTTPException, Request, Depends


JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 60 * 24 * 7  # 7 days session for simplicity (single token)
KIOSK_SESSION_MINUTES = 60 * 4
COOKIE_NAME = "il_token"


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def _secret() -> str:
    return os.environ["JWT_SECRET"]


def create_access_token(
    user_id: str,
    email: str,
    role: str,
    *,
    expires_minutes: int = ACCESS_TOKEN_MINUTES,
    scope: str | None = None,
    extra_claims: dict | None = None,
    token_version: int = 0,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
        "tv": token_version,
    }
    if scope:
        payload["scope"] = scope
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, _secret(), algorithm=JWT_ALGORITHM)


def create_kiosk_token(user_id: str, email: str, session_version: int = 0) -> str:
    return create_access_token(
        user_id,
        email,
        "kiosk",
        expires_minutes=KIOSK_SESSION_MINUTES,
        scope="kiosk",
        extra_claims={"kvs": session_version},
    )


def verify_kiosk_password(candidate: str, expected: str | None) -> bool:
    if not expected:
        return False
    return secrets.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def decode_token(token: str) -> dict:
    return jwt.decode(token, _secret(), algorithms=[JWT_ALGORITHM])


def set_auth_cookie(response, token: str, *, max_age_minutes: int = ACCESS_TOKEN_MINUTES) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=max_age_minutes * 60,
        path="/",
    )


def clear_auth_cookie(response) -> None:
    response.delete_cookie(key=COOKIE_NAME, path="/", samesite="none", secure=True)


def get_token_from_request(request: Request) -> Optional[str]:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None


async def get_current_user_optional(request: Request) -> Optional[dict]:
    """Returns user dict if authenticated, else None."""
    from server import db  # late import to avoid cycle

    token = get_token_from_request(request)
    if not token:
        return None
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        return None
    user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0})
    if not user or user.get("deletedAt"):
        return None
    is_kiosk_user = user.get("role") == "kiosk"
    is_kiosk_token = payload.get("scope") == "kiosk"
    if is_kiosk_user != is_kiosk_token:
        return None
    if is_kiosk_user:
        settings = await db.kiosk_settings.find_one(
            {"_id": "kiosk_auth"},
            {"sessionVersion": 1},
        )
        current_version = (settings or {}).get("sessionVersion", 0)
        if payload.get("kvs", 0) != current_version:
            return None
    elif payload.get("tv", 0) != user.get("tokenVersion", 0):
        return None
    user.pop("passwordHash", None)
    return user


async def get_current_user(request: Request) -> dict:
    user = await get_current_user_optional(request)
    if not user:
        raise HTTPException(status_code=401, detail="Niet geauthenticeerd")
    # Het kiosk-account is strikt alleen-lezen: niets wijzigen en geen upload-handtekeningen.
    # Hier centraal, zodat ook nieuwe routes er automatisch onder vallen.
    if user.get("role") == "kiosk" and (
        request.method not in ("GET", "HEAD", "OPTIONS") or "/cloudinary/" in request.url.path
    ):
        raise HTTPException(status_code=403, detail="Het kiosk-account is alleen-lezen")
    return user


async def get_validated_user(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") == "kiosk":
        raise HTTPException(status_code=403, detail="Kiosk-account heeft geen gebruikersrechten")
    if user.get("status") != "validated":
        raise HTTPException(
            status_code=403,
            detail="Account is nog niet gevalideerd door een beheerder",
        )
    return user


async def get_donateur_or_validated_user(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") == "kiosk":
        raise HTTPException(status_code=403, detail="Kiosk-account heeft geen gebruikersrechten")
    if user.get("role") == "donateur":
        return user
    if user.get("status") == "validated":
        return user
    raise HTTPException(status_code=403, detail="Toegang vereist een gevalideerd account of donateur-rol")


async def get_admin_user(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin-toegang vereist")
    return user
