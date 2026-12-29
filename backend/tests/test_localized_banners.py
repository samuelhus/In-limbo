import asyncio

from routes import banners as banner_routes


async def fake_load_banner(_org_id, _year, _lang="nl"):
    return (
        {"id": "org1", "slug": "org 1", "name": "Test Org"},
        {"totalCo2Kg": 12.35},
        "https://example.test/banner-verificatie/token",
    )


def test_banner_html_uses_localized_org_and_home_urls(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(banner_routes, "_load_banner", fake_load_banner)

    response = asyncio.run(banner_routes.impact_banner_html("org1", year=None, lang="fr"))
    body = response.body.decode()

    assert 'href="https://example.test/fr/organisations/org%201"' in body
    assert 'class="site-link" href="https://example.test/fr"' in body


def test_banner_svg_uses_localized_home_and_keeps_functional_verification(monkeypatch):
    captured = {}

    def fake_render_banner_svg(**kwargs):
        captured.update(kwargs)
        return "<svg xmlns=\"http://www.w3.org/2000/svg\"></svg>"

    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(banner_routes, "_load_banner", fake_load_banner)
    monkeypatch.setattr(banner_routes, "render_banner_svg", fake_render_banner_svg)

    asyncio.run(banner_routes.impact_banner_svg(
        "org1", year=None, lang="fr", download=False, variant="static",
    ))

    assert captured["site_url"] == "https://example.test/fr"
    assert captured["verification_url"] == "https://example.test/banner-verificatie/token"
