import xml.etree.ElementTree as ET

from localized_urls import get_frontend_url

SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML_NS = "http://www.w3.org/1999/xhtml"
PUBLIC_LISTING_STATUSES = ["beschikbaar", "in_magazijn", "herbestemd"]
STATIC_ROUTES = [
    ("home", "weekly", "1.0"),
    ("catalogus", "daily", "0.9"),
    ("overOns", "monthly", "0.8"),
    ("contact", "monthly", "0.7"),
    ("partners", "monthly", "0.6"),
    ("nieuws", "weekly", "0.6"),
    ("inspiratie", "weekly", "0.6"),
    ("praktischeInfo", "monthly", "0.5"),
    ("vrijeBijdrage", "monthly", "0.5"),
    ("impactMethodologie", "monthly", "0.5"),
    ("game", "monthly", "0.4"),
    ("voorwaarden", "yearly", "0.3"),
    ("privacy", "yearly", "0.3"),
]

ET.register_namespace("", SITEMAP_NS)
ET.register_namespace("xhtml", XHTML_NS)


def _lastmod(doc):
    value = doc.get("updatedAt") or doc.get("publicationDate") or doc.get("createdAt")
    return value[:10] if value and len(value) >= 10 else None


def _add_url(root, route_key, languages, changefreq, priority, params=None, lastmod=None):
    params = params or {}
    languages = [lang for lang in ("nl", "fr") if lang in set(languages)]
    if not languages:
        return

    urls = {
        lang: get_frontend_url(route_key, lang, **params)
        for lang in languages
    }
    for lang in languages:
        url = ET.SubElement(root, f"{{{SITEMAP_NS}}}url")
        ET.SubElement(url, f"{{{SITEMAP_NS}}}loc").text = urls[lang]
        if lastmod:
            ET.SubElement(url, f"{{{SITEMAP_NS}}}lastmod").text = lastmod
        ET.SubElement(url, f"{{{SITEMAP_NS}}}changefreq").text = changefreq
        ET.SubElement(url, f"{{{SITEMAP_NS}}}priority").text = priority
        for alternate_lang in languages:
            ET.SubElement(url, f"{{{XHTML_NS}}}link", {
                "rel": "alternate",
                "hreflang": f"{alternate_lang}-BE",
                "href": urls[alternate_lang],
            })
        ET.SubElement(url, f"{{{XHTML_NS}}}link", {
            "rel": "alternate",
            "hreflang": "x-default",
            "href": urls.get("nl", urls[languages[0]]),
        })


def build_sitemap(news_docs, listing_docs):
    root = ET.Element(f"{{{SITEMAP_NS}}}urlset")
    for route_key, changefreq, priority in STATIC_ROUTES:
        _add_url(root, route_key, ("nl", "fr"), changefreq, priority)

    for post in news_docs:
        post_type = post.get("postType")
        if post_type not in ("nieuws", "inspiratie") or not post.get("id"):
            continue
        route_key = "nieuwsDetail" if post_type == "nieuws" else "inspiratieDetail"
        languages = (post.get("languages") or []) if post_type == "nieuws" else ("nl", "fr")
        _add_url(
            root,
            route_key,
            languages,
            "weekly" if post_type == "nieuws" else "monthly",
            "0.6",
            {"id": post["id"]},
            _lastmod(post),
        )

    for listing in listing_docs:
        listing_id = listing.get("slug") or listing.get("id")
        if not listing_id or listing.get("status") not in PUBLIC_LISTING_STATUSES:
            continue
        _add_url(
            root,
            "listingDetail",
            ("nl", "fr"),
            "daily",
            "0.8",
            {"id": listing_id},
            _lastmod(listing),
        )

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
