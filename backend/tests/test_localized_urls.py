from localized_urls import get_frontend_path, get_frontend_url


def test_static_routes_use_language_prefixes_and_translated_slugs():
    assert get_frontend_path("home", "nl") == "/nl"
    assert get_frontend_path("home", "fr") == "/fr"
    assert get_frontend_path("catalogus", "nl") == "/nl/catalogus"
    assert get_frontend_path("catalogus", "fr") == "/fr/catalogue"
    assert get_frontend_path("vrijeBijdrage", "fr") == "/fr/prix-libre"


def test_dynamic_routes_preserve_and_encode_ids():
    assert get_frontend_path("listingDetail", "nl", id="abc123") == "/nl/aanbieding/abc123"
    assert get_frontend_path("listingDetail", "fr", id="abc123") == "/fr/offre/abc123"
    assert get_frontend_path("organisationDetail", "fr", id="org 1/2") == "/fr/organisations/org%201%2F2"
    assert get_frontend_path("nieuwsDetail", "fr", id="nieuws-1") == "/fr/actualites/nieuws-1"
    assert get_frontend_path("inspiratieDetail", "nl", id="inspiratie-1") == "/nl/inspiratie/inspiratie-1"
    assert get_frontend_path("game", "fr") == "/fr/jeu"


def test_unknown_language_falls_back_to_dutch():
    assert get_frontend_path("listingDetail", "de", id="abc123") == "/nl/aanbieding/abc123"
    assert get_frontend_path("listingDetail", "fr-BE", id="abc123") == "/fr/offre/abc123"
    assert get_frontend_path("listingDetail", None, id="abc123") == "/nl/aanbieding/abc123"


def test_frontend_url_uses_explicit_or_environment_base_url(monkeypatch):
    assert get_frontend_url(
        "listingDetail", "fr", base_url="https://example.test/", id="abc123",
    ) == "https://example.test/fr/offre/abc123"

    monkeypatch.setenv("FRONTEND_URL", "https://env.example.test/")
    assert get_frontend_url("organisationDetail", id="org-1") == "https://env.example.test/nl/organisaties/org-1"
