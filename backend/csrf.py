from __future__ import annotations

import os

from starlette.requests import Request
from starlette.responses import JSONResponse

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def allowed_origins() -> set[str]:
    frontend_url = (
        os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")
        or "http://localhost:3000"
    )
    origins = {frontend_url, "http://localhost:3000"}
    if frontend_url.startswith("https://"):
        host = frontend_url.removeprefix("https://")
        if host.startswith("www."):
            host = host[4:]
        origins.add(f"https://{host}")
        origins.add(f"https://www.{host}")
    return origins


async def csrf_protection(request: Request, call_next):
    if request.method in UNSAFE_METHODS:
        origin = request.headers.get("origin")
        fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
        if (origin and origin not in allowed_origins()) or fetch_site == "cross-site":
            return JSONResponse(
                status_code=403,
                content={"detail": "Cross-site request geweigerd"},
            )
    return await call_next(request)
