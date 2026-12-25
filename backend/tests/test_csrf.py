import re
from pathlib import Path

import pytest
from fastapi import Response
from fastapi.testclient import TestClient

from auth import clear_auth_cookie, set_auth_cookie
from csrf import allowed_origins, csrf_protection


class _Request:
    def __init__(self, method="POST", headers=None):
        self.method = method
        self.headers = headers or {}


async def _next(request):
    return "next"


def test_auth_cookie_uses_lax_and_secure():
    response = Response()
    set_auth_cookie(response, "token")
    cookie = response.headers["set-cookie"].lower()
    assert "samesite=lax" in cookie
    assert "secure" in cookie
    assert "httponly" in cookie


def test_clear_auth_cookie_uses_matching_attributes():
    response = Response()
    clear_auth_cookie(response)
    cookie = response.headers["set-cookie"].lower()
    assert "samesite=lax" in cookie
    assert "secure" in cookie


def test_allowed_origins_include_canonical_www_and_localhost(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    assert allowed_origins() == {
        "https://inlimbo.brussels",
        "https://www.inlimbo.brussels",
        "http://localhost:3000",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("origin", [
    "https://inlimbo.brussels",
    "https://www.inlimbo.brussels",
    "http://localhost:3000",
])
async def test_allowed_origin_passes(monkeypatch, origin):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    request = _Request(headers={"origin": origin})
    assert await csrf_protection(request, _next) == "next"


@pytest.mark.asyncio
async def test_cross_site_origin_is_rejected(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    request = _Request(headers={"origin": "https://evil.example"})
    response = await csrf_protection(request, _next)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_cross_site_fetch_metadata_is_rejected(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    request = _Request(headers={"sec-fetch-site": "cross-site"})
    response = await csrf_protection(request, _next)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_requests_without_browser_headers_pass(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    assert await csrf_protection(_Request(), _next) == "next"


@pytest.mark.asyncio
async def test_safe_methods_are_not_blocked(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    request = _Request(
        method="GET",
        headers={"origin": "https://evil.example", "sec-fetch-site": "cross-site"},
    )
    assert await csrf_protection(request, _next) == "next"


def test_registered_middleware_rejects_cross_site_post(monkeypatch):
    from fastapi import FastAPI

    monkeypatch.setenv("FRONTEND_URL", "https://inlimbo.brussels")
    app = FastAPI()
    app.middleware("http")(csrf_protection)

    @app.post("/api/test")
    async def endpoint():
        return {"ok": True}

    client = TestClient(app)
    assert client.post(
        "/api/test", headers={"Origin": "https://evil.example"},
    ).status_code == 403
    assert client.post(
        "/api/test", headers={"Origin": "https://inlimbo.brussels"},
    ).status_code == 200


def test_anubis_auth_exception_is_limited_to_session_routes():
    policy = (Path(__file__).parents[2] / "anubis-policy.yaml").read_text()
    patterns = re.findall(r'path_regex:\s*"([^"]+)"', policy)
    auth_patterns = [pattern for pattern in patterns if pattern.startswith("^/api/auth")]
    assert auth_patterns == ["^/api/auth/(login|me|logout)$"]
    assert "^/api/(admin|cloudinary)/" in patterns
