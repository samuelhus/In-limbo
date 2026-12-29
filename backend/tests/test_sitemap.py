import xml.etree.ElementTree as ET
from pathlib import Path

from sitemap import SITEMAP_NS, XHTML_NS, build_sitemap

NS = {"sm": SITEMAP_NS, "xhtml": XHTML_NS}


def _locations(root):
    return [node.text for node in root.findall("sm:url/sm:loc", NS)]


def test_static_sitemap_contains_both_languages_without_legacy_or_org_urls(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")

    root = ET.fromstring(build_sitemap([], []))
    locations = _locations(root)

    assert len(locations) == 26
    assert "https://example.test/nl" in locations
    assert "https://example.test/fr" in locations
    assert "https://example.test/nl/catalogus" in locations
    assert "https://example.test/fr/catalogue" in locations
    assert "https://example.test/nl/spel" in locations
    assert "https://example.test/fr/jeu" in locations
    assert "https://example.test/fr/prix-libre" in locations
    assert "https://example.test/catalogus" not in locations
    assert not any("/organisaties/" in url or "/organisations/" in url for url in locations)

    alternates = root.findall("sm:url[1]/xhtml:link", NS)
    assert {node.attrib["hreflang"] for node in alternates} == {"nl-BE", "fr-BE", "x-default"}


def test_dynamic_sitemap_follows_language_and_listing_visibility(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")
    news = [
        {"id": "n1", "postType": "nieuws", "languages": ["nl"], "updatedAt": "2026-12-28T10:00:00Z"},
        {"id": "n2", "postType": "nieuws", "languages": ["fr"], "createdAt": "2026-12-27T10:00:00Z"},
        {"id": "n3", "postType": "nieuws", "languages": []},
        {"id": "i1", "postType": "inspiratie", "languages": None},
    ]
    listings = [
        {"id": "l1", "slug": "hout 1", "status": "beschikbaar", "updatedAt": "2026-12-26T10:00:00Z"},
        {"id": "l2", "status": "herbestemd"},
        {"id": "l3", "status": "gearchiveerd"},
    ]

    root = ET.fromstring(build_sitemap(news, listings))
    locations = _locations(root)

    assert "https://example.test/nl/nieuws/n1" in locations
    assert "https://example.test/fr/actualites/n1" not in locations
    assert "https://example.test/fr/actualites/n2" in locations
    assert "https://example.test/nl/nieuws/n2" not in locations
    assert "https://example.test/nl/inspiratie/i1" in locations
    assert "https://example.test/fr/inspiration/i1" in locations
    assert "https://example.test/nl/aanbieding/hout%201" in locations
    assert "https://example.test/fr/offre/hout%201" in locations
    assert "https://example.test/nl/aanbieding/l2" in locations
    assert not any("/l3" in url for url in locations)
    assert not any("/organisaties/" in url or "/organisations/" in url for url in locations)

    dutch_news = root.find("sm:url[sm:loc='https://example.test/nl/nieuws/n1']", NS)
    assert dutch_news.find("sm:lastmod", NS).text == "2026-12-28"
    assert {node.attrib["hreflang"] for node in dutch_news.findall("xhtml:link", NS)} == {"nl-BE", "x-default"}


def test_checked_in_static_sitemap_matches_builder(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://www.inlimbo.brussels")
    path = Path(__file__).parents[2] / "frontend" / "public" / "sitemap.xml"

    expected = ET.fromstring(build_sitemap([], []))
    actual = ET.parse(path).getroot()

    assert _locations(actual) == _locations(expected)
