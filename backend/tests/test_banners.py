import asyncio

import pytest

from banner_render import render_banner_svg
from banners import BannerTokenError, create_banner_token, verify_banner_token
from routes import banners as banner_routes


def test_banner_token_roundtrip_and_tamper(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    token = create_banner_token("org1", 2026, 12.345, "2026-12-19T10:00:00+00:00")

    payload = verify_banner_token(token)
    assert payload == {
        "orgId": "org1",
        "year": 2026,
        "co2Kg": 12.35,
        "issuedAt": "2026-12-19T10:00:00+00:00",
    }

    replacement = "A" if token[-1] != "A" else "B"
    with pytest.raises(BannerTokenError):
        verify_banner_token(token[:-1] + replacement)


def test_banner_svg_contains_co2_without_material_details():
    token = create_banner_token("org1", None, 12.35, "2026-12-19T10:00:00+00:00")
    svg = render_banner_svg(
        organisation="Test Org",
        year=None,
        co2_kg=12.35,
        verification_url=f"https://example.com/banner-verificatie/{token}",
    )

    assert "Test Org" in svg
    assert "12.35 kg CO2-eq" in svg
    assert "Hout" not in svg
    assert "Gewicht" not in svg
    assert "byCategory" not in svg


def test_verify_banner_returns_only_co2_details(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    token = create_banner_token("org1", 2026, 12.35, "2026-12-19T10:00:00+00:00")

    class Organisations:
        async def find_one(self, _query, _projection=None):
            return {"id": "org1", "name": "Test Org", "status": "active"}

    class DB:
        organisations = Organisations()

    monkeypatch.setattr(banner_routes, "db", DB())
    result = asyncio.run(banner_routes.verify_banner(token))

    assert result["valid"] is True
    assert result["banner"] == {
        "organisation": "Test Org",
        "year": 2026,
        "totalCo2Kg": 12.35,
        "issuedAt": "2026-12-19T10:00:00+00:00",
    }
    assert "totalWeightKg" not in result["banner"]
    assert "byCategory" not in result["banner"]


def test_banner_variants_have_distinct_labels_and_site_link(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    token = create_banner_token("org1", 2026, 12.35, "2026-12-19T10:00:00+00:00")
    embedded = render_banner_svg(
        organisation="Test Org",
        year=2026,
        co2_kg=12.35,
        verification_url=f"https://example.com/{token}",
        variant="embedded",
        site_url="https://inlimbo.brussels",
    )
    static = render_banner_svg(
        organisation="Test Org",
        year=2026,
        co2_kg=12.35,
        verification_url=f"https://example.com/{token}",
        variant="static",
        site_url="https://inlimbo.brussels",
    )

    assert "LIVE" in embedded
    assert "MOMENTOPNAME" not in embedded
    assert "MOMENTOPNAME" in static
    assert "LIVE" not in static
    assert "inlimbo.brussels" in embedded
    assert "inlimbo.brussels" in static
