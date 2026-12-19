from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
from datetime import datetime, timezone


class BannerTokenError(ValueError):
    pass


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _signature(encoded_payload: str) -> str:
    secret = os.environ["JWT_SECRET"].encode("utf-8")
    key = hmac.new(secret, b"inlimbo-impact-banner-v1", hashlib.sha256).digest()
    digest = hmac.new(key, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return _encode(digest)


def create_banner_token(
    org_id: str,
    year: int | None,
    co2_kg: float,
    issued_at: str | None = None,
) -> str:
    co2 = float(co2_kg)
    if not math.isfinite(co2) or co2 < 0:
        raise ValueError("CO2 moet een eindig, niet-negatief getal zijn")
    payload = {
        "v": 1,
        "o": org_id,
        "y": year,
        "c": round(co2, 2),
        "i": issued_at or datetime.now(timezone.utc).isoformat(),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    encoded = _encode(raw)
    return f"{encoded}.{_signature(encoded)}"


def verify_banner_token(token: str) -> dict:
    try:
        if not token or len(token) > 4096:
            raise ValueError("Ongeldige tokenlengte")
        encoded, signature = token.rsplit(".", 1)
        if not hmac.compare_digest(signature, _signature(encoded)):
            raise ValueError("Ongeldige handtekening")
        payload = json.loads(_decode(encoded).decode("utf-8"))
        if not isinstance(payload, dict) or payload.get("v") != 1:
            raise ValueError("Ongeldige payload")
        org_id = payload.get("o")
        year = payload.get("y")
        co2 = payload.get("c")
        issued_at = payload.get("i")
        if not isinstance(org_id, str) or not org_id:
            raise ValueError("Ongeldige organisatie")
        if year is not None and (isinstance(year, bool) or not isinstance(year, int)):
            raise ValueError("Ongeldig jaar")
        if isinstance(co2, bool) or not isinstance(co2, (int, float)):
            raise ValueError("Ongeldige CO2-waarde")
        if not math.isfinite(float(co2)) or float(co2) < 0:
            raise ValueError("Ongeldige CO2-waarde")
        if not isinstance(issued_at, str) or not issued_at:
            raise ValueError("Ongeldige datum")
        return {
            "orgId": org_id,
            "year": year,
            "co2Kg": float(co2),
            "issuedAt": issued_at,
        }
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BannerTokenError("Ongeldige bannertoken") from exc
