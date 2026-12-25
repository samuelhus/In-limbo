from urllib.parse import parse_qs, urlsplit

import pytest

from email_template_defaults import DEFAULT_TEMPLATES
from email_templates import (
    build_dropoff_mailto,
    list_templates,
    render_email_content,
    render_override,
    render_template,
    reset_template,
    sanitize_email_html,
    save_template,
)
from notifications import render_email


class _Overrides:
    def __init__(self, docs=None):
        self.docs = docs or {}

    async def find_one(self, query, projection=None):
        return self.docs.get((query["key"], query["language"]))

    async def update_one(self, query, update, upsert=False):
        key = (query["key"], query["language"])
        self.docs[key] = {"content": update["$set"]["content"]}

    async def delete_one(self, query):
        self.docs.pop((query["key"], query["language"]), None)


class _DB:
    def __init__(self, docs=None):
        self.email_template_overrides = _Overrides(docs)


@pytest.mark.asyncio
@pytest.mark.parametrize("key", list(DEFAULT_TEMPLATES))
async def test_default_fallback_is_unchanged(key):
    db = _DB()
    for lang in ("nl", "fr"):
        if lang not in DEFAULT_TEMPLATES[key]:
            continue
        fallback = {
            "title": "Titel",
            "subject": "Subject",
            "body_lines": ["Body"],
            "cta_text": "CTA",
            "cta_url": "https://example.com",
        }
        result = await render_template(key, lang, {}, db, fallback)
        assert result is fallback
        assert render_email_content(result) == render_email(
            "Titel", ["Body"], cta_text="CTA", cta_url="https://example.com",
        )


@pytest.mark.asyncio
async def test_override_uses_placeholders_and_preserves_cta_url():
    db = _DB({
        ("password_reset_request", "nl"): {
            "content": {
                "title": "Custom {first}",
                "subject": "Reset {first}",
                "body_html": "<p>Halo {first}</p><script>alert(1)</script>",
                "cta_text": "Klik {first}",
            }
        }
    })
    fallback = {
        "title": "Default",
        "subject": "Default",
        "body_lines": ["Default"],
        "cta_text": "Default",
        "cta_url": "https://reset.example",
    }
    result = await render_template(
        "password_reset_request", "nl", {"first": "Lotte"}, db, fallback,
    )
    assert result["title"] == "Custom Lotte"
    assert result["subject"] == "Reset Lotte"
    assert result["cta_text"] == "Klik Lotte"
    assert result["cta_url"] == "https://reset.example"
    assert "Halo Lotte" in result["body_html"]
    assert "script" not in result["body_html"]


@pytest.mark.asyncio
async def test_invalid_override_falls_back():
    db = _DB({
        ("password_reset_request", "nl"): {
            "content": {
                "title": "Custom",
                "subject": "Custom",
                "body_html": "<p>{unknown}</p>",
                "cta_text": None,
            }
        }
    })
    fallback = {"title": "Default", "subject": "Default", "body_lines": ["Default"]}
    result = await render_template("password_reset_request", "nl", {}, db, fallback)
    assert result is fallback


def test_sanitizer_removes_scripts_and_unsafe_attributes():
    result = sanitize_email_html(
        '<p>Hello <strong>world</strong><script>alert(1)</script>'
        '<a href="javascript:alert(1)">link</a>'
        '<img src="https://example.com/image.jpg" onerror="alert(1)"></p>'
    )
    assert "<strong>world</strong>" in result
    assert "script" not in result
    assert "javascript" not in result
    assert "onerror" not in result
    assert 'src="https://example.com/image.jpg"' in result


def test_raw_html_placeholders_are_sanitized():
    result = render_override(
        "contact_message", "nl",
        {
            "title": "Contact",
            "subject": "Contact {contact_name}",
            "body_html": "<p>{reply_link}</p><p>{photos}</p>",
            "cta_text": None,
        },
        {
            "contact_name": "Sam",
            "reply_link": '<a href="mailto:a@example.com">Antwoord</a>',
            "photos": '<img src="https://example.com/image.jpg" onerror="alert(1)">',
        },
    )
    assert result["subject"] == "Contact Sam"
    assert '<a href="mailto:a@example.com">Antwoord</a>' in result["body_html"]
    assert "onerror" not in result["body_html"]


@pytest.mark.asyncio
async def test_dropoff_default_mailto_matches_current_text():
    report = {
        "type": "deadline_approaching",
        "targetTitle": "Hout",
        "meta": {
            "offererEmail": "owner@example.com",
            "organisationName": "Atelier Brussel",
            "language": "nl",
            "deadline": "2026-12-25",
        },
    }
    mailto = await build_dropoff_mailto("dropoff_deadline_approaching", report, _DB())
    query = parse_qs(urlsplit(mailto).query)
    assert query["subject"] == ["Deadline aanbieding In Limbo - 'Hout'"]
    assert query["body"] == [
        "Beste Atelier Brussel,\n\n"
        "De deadline van je aanbieding 'Hout' op 25 december 2026 nadert, maar we hebben nog geen match gevonden. "
        "We vinden de materialen echter wel interessant voor onze partners.\n\n"
        "Als de materialen weg moeten, kunnen ze altijd in ons magazijn worden afgezet. "
        "Laat het ons weten als je dat wilt; dan sturen we een code voor de drop-offzone. "
        "Je kunt de materialen ook op donderdag langskomen om ze af te zetten.\n\n"
        "Met vriendelijke groeten,\nIn Limbo"
    ]


@pytest.mark.asyncio
async def test_save_list_and_reset_template():
    db = _DB()
    content = {
        "title": "Custom {first}",
        "subject": "Reset {first}",
        "body_html": "<p>Halo {first}</p>",
        "cta_text": "Klik {first}",
    }
    await save_template(db, "password_reset_request", "nl", content, "admin-1")
    templates = await list_templates(db)
    entry = next(item for item in templates if item["key"] == "password_reset_request")
    assert entry["languages"]["nl"]["override"]["subject"] == "Reset {first}"
    assert entry["languages"]["nl"]["placeholders"][0]["key"] == "first"
    await reset_template(db, "password_reset_request", "nl")
    assert db.email_template_overrides.docs == {}
