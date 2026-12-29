import asyncio

from routes import og


class Listings:
    async def find_one(self, _query):
        return {
            "id": "abc123",
            "title": "Houten pallets",
            "description": "Vijf goede pallets",
            "status": "beschikbaar",
            "photos": [],
        }


class DB:
    listings = Listings()


class ArchivedListings(Listings):
    async def find_one(self, query):
        return {**await super().find_one(query), "status": "gearchiveerd"}


class ArchivedDB(DB):
    listings = ArchivedListings()


def test_og_listing_defaults_to_dutch_url(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(og, "db", DB())

    response = asyncio.run(og.og_preview_listing("abc123"))
    body = response.body.decode()

    assert '<html lang="nl">' in body
    assert '<meta name="robots" content="index,follow" />' in body
    assert 'content="https://example.test/nl/aanbieding/abc123"' in body
    assert '<link rel="canonical" href="https://example.test/nl/aanbieding/abc123" />' in body
    assert '<meta property="og:locale" content="nl_BE" />' in body
    assert '<meta property="og:locale:alternate" content="fr_BE" />' in body
    assert '<link rel="alternate" hreflang="fr-BE" href="https://example.test/fr/offre/abc123" />' in body
    assert '<link rel="alternate" hreflang="x-default" href="https://example.test/nl/aanbieding/abc123" />' in body


def test_og_listing_uses_french_url_and_encodes_slug(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(og, "db", DB())

    response = asyncio.run(og.og_preview_listing("abc 123", "fr"))
    body = response.body.decode()

    assert '<html lang="fr">' in body
    assert 'content="https://example.test/fr/offre/abc%20123"' in body
    assert '<link rel="canonical" href="https://example.test/fr/offre/abc%20123" />' in body
    assert '<meta property="og:locale" content="fr_BE" />' in body
    assert '<meta property="og:locale:alternate" content="nl_BE" />' in body
    assert '<link rel="alternate" hreflang="nl-BE" href="https://example.test/nl/aanbieding/abc%20123" />' in body
    assert '<link rel="alternate" hreflang="x-default" href="https://example.test/nl/aanbieding/abc%20123" />' in body


def test_og_archived_listing_is_noindex(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(og, "db", ArchivedDB())

    response = asyncio.run(og.og_preview_listing("abc123"))
    body = response.body.decode()

    assert '<meta name="robots" content="noindex,nofollow" />' in body
