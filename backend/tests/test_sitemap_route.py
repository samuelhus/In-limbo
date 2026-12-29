import asyncio
import xml.etree.ElementTree as ET

from routes import sitemap as sitemap_routes
from sitemap import PUBLIC_LISTING_STATUSES, SITEMAP_NS


class Cursor:
    def __init__(self, docs):
        self.docs = docs

    async def to_list(self, _limit):
        return self.docs


class Collection:
    def __init__(self, docs):
        self.docs = docs
        self.query = None

    def find(self, query, _projection):
        self.query = query
        return Cursor(self.docs)


class DB:
    news = Collection([
        {"id": "n1", "postType": "nieuws", "languages": ["fr"]},
    ])
    listings = Collection([
        {"id": "l1", "slug": "hout", "status": "beschikbaar"},
    ])


def test_sitemap_route_returns_xml_with_public_listing_filter(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    monkeypatch.setattr(sitemap_routes, "db", DB())

    response = asyncio.run(sitemap_routes.sitemap())
    root = ET.fromstring(response.body)
    locations = [node.text for node in root.findall(f"{{{SITEMAP_NS}}}url/{{{SITEMAP_NS}}}loc")]

    assert response.media_type == "application/xml"
    assert response.headers["cache-control"] == "public, max-age=3600"
    assert DB.listings.query == {"status": {"$in": PUBLIC_LISTING_STATUSES}}
    assert "https://example.test/fr/actualites/n1" in locations
    assert "https://example.test/nl/aanbieding/hout" in locations
