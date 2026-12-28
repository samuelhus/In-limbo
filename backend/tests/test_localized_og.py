import asyncio

from routes import og


class Listings:
    async def find_one(self, _query):
        return {
            "id": "abc123",
            "title": "Houten pallets",
            "description": "Vijf goede pallets",
            "photos": [],
        }


class DB:
    listings = Listings()


def test_og_listing_defaults_to_dutch_url(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(og, "db", DB())

    response = asyncio.run(og.og_preview_listing("abc123"))
    body = response.body.decode()

    assert '<html lang="nl">' in body
    assert 'content="https://example.test/nl/aanbieding/abc123"' in body
    assert '<link rel="canonical" href="https://example.test/nl/aanbieding/abc123" />' in body


def test_og_listing_uses_french_url_and_encodes_slug(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(og, "db", DB())

    response = asyncio.run(og.og_preview_listing("abc 123", "fr"))
    body = response.body.decode()

    assert '<html lang="fr">' in body
    assert 'content="https://example.test/fr/offre/abc%20123"' in body
    assert '<link rel="canonical" href="https://example.test/fr/offre/abc%20123" />' in body
