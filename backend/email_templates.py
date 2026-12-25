from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit

from email_template_defaults import DEFAULT_TEMPLATES, PLACEHOLDER_INFO

logger = logging.getLogger(__name__)
PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
ALLOWED_TAGS = {"p", "br", "strong", "em", "b", "i", "u", "s", "ul", "ol", "li", "a", "h2", "h3", "blockquote", "img"}
DANGEROUS_TAGS = {"script", "style", "iframe", "object", "embed", "svg", "math", "template"}
VOID_TAGS = {"br", "img"}


def _safe_url(value, schemes):
    if not value or any(ord(char) < 32 for char in value):
        return False
    try:
        return urlsplit(value).scheme.lower() in schemes
    except ValueError:
        return False


class _EmailSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.suppressed = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DANGEROUS_TAGS:
            self.suppressed += 1
            return
        if self.suppressed or tag not in ALLOWED_TAGS:
            return
        if tag == "a":
            rendered = self._link(attrs)
        elif tag == "img":
            rendered = self._image(attrs)
        else:
            rendered = f"<{tag}>"
        if rendered:
            self.parts.append(rendered)

    def handle_startendtag(self, tag, attrs):
        if tag.lower() in DANGEROUS_TAGS or self.suppressed:
            return
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DANGEROUS_TAGS:
            if self.suppressed:
                self.suppressed -= 1
            return
        if not self.suppressed and tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.suppressed:
            self.parts.append(html.escape(data, quote=False))

    def _link(self, attrs):
        values = dict(attrs)
        href = values.get("href", "")
        if not _safe_url(href, {"http", "https", "mailto"}):
            return ""
        rendered = f'<a href="{html.escape(href, quote=True)}"'
        if values.get("target") == "_blank":
            rendered += ' target="_blank" rel="noopener noreferrer"'
        return rendered + ">"

    def _image(self, attrs):
        values = dict(attrs)
        src = values.get("src", "")
        if not _safe_url(src, {"http", "https"}):
            return ""
        rendered = f'<img src="{html.escape(src, quote=True)}"'
        width = values.get("width", "")
        if width.isdigit():
            rendered += f' width="{width}"'
        rendered += f' alt="{html.escape(values.get("alt", ""), quote=True)}"/>'
        return rendered


def sanitize_email_html(value):
    parser = _EmailSanitizer()
    parser.feed(str(value or ""))
    parser.close()
    return "".join(parser.parts)


def _definition(key, lang):
    definition = DEFAULT_TEMPLATES.get(key)
    if not definition or lang not in definition:
        raise ValueError("Onbekende mailtemplate of taal")
    return definition


def _plain(value):
    return str(value or "").replace("\r", " ").replace("\n", " ").strip()


def _raw_in_attribute(template, name):
    token = "{" + name + "}"
    return re.search(r"<[^>]*" + re.escape(token) + r"[^>]*>", template) is not None


def validate_content(key, lang, content):
    definition = _definition(key, lang)
    template = definition[lang]
    allowed = set(template["placeholders"])
    html_allowed = set(definition.get("html_placeholders", []))
    title = _plain(content.get("title"))
    subject = _plain(content.get("subject"))
    body = str(content.get("body_html") or "")
    cta = _plain(content.get("cta_text")) or None
    if not title or not subject or not body.strip():
        raise ValueError("Titel, onderwerp en body zijn verplicht")
    for field, value in (("title", title), ("subject", subject), ("body_html", body), ("cta_text", cta or "")):
        for name in PLACEHOLDER_RE.findall(value):
            if name not in allowed:
                raise ValueError(f"Onbekende placeholder: {name}")
            if field != "body_html" and name in html_allowed:
                raise ValueError(f"HTML-placeholder mag alleen in de body: {name}")
            if field == "body_html" and name in html_allowed and _raw_in_attribute(body, name):
                raise ValueError(f"HTML-placeholder mag niet in een attribuut: {name}")
    return {
        "title": title,
        "subject": subject,
        "body_html": sanitize_email_html(body),
        "cta_text": cta,
    }


def _replace_text(value, context, allowed, field, html_allowed, raw_tokens):
    def replace(match):
        name = match.group(1)
        if name not in allowed:
            raise ValueError(f"Onbekende placeholder: {name}")
        if field == "body_html" and name in html_allowed:
            token = f"%%EMAIL_RAW_{name}%%"
            raw_tokens[name] = token
            return token
        value = context.get(name, "")
        if field == "body_html":
            return html.escape(str(value)).replace("\n", "<br/>")
        return str(value).replace("\r", " ").replace("\n", " ")
    return PLACEHOLDER_RE.sub(replace, str(value or ""))


def render_override(key, lang, content, context):
    cleaned = validate_content(key, lang, content)
    definition = _definition(key, lang)
    allowed = set(definition[lang]["placeholders"])
    html_allowed = set(definition.get("html_placeholders", []))
    raw_tokens = {}
    body = _replace_text(cleaned["body_html"], context, allowed, "body_html", html_allowed, raw_tokens)
    body = sanitize_email_html(body)
    for name, token in raw_tokens.items():
        body = body.replace(token, sanitize_email_html(str(context.get(name, ""))))
    title = html.escape(_replace_text(cleaned["title"], context, allowed, "title", html_allowed, raw_tokens), quote=False)
    subject = _replace_text(cleaned["subject"], context, allowed, "subject", html_allowed, raw_tokens)
    cta = cleaned.get("cta_text")
    cta = html.escape(_replace_text(cta, context, allowed, "cta_text", html_allowed, raw_tokens), quote=False) if cta else None
    return {
        "title": title,
        "subject": subject,
        "body_html": body,
        "cta_text": cta,
    }


async def get_override(db, key, lang):
    collection = getattr(db, "email_template_overrides", None)
    if collection is None:
        return None
    return await collection.find_one(
        {"key": key, "language": lang}, {"_id": 0},
    )


async def render_template(key, lang, context, db, fallback):
    override = await get_override(db, key, lang)
    if not override:
        return fallback
    try:
        rendered = render_override(key, lang, override["content"], context)
        rendered["cta_url"] = fallback.get("cta_url")
        return rendered
    except Exception as exc:
        logger.warning("Mailtemplate %s/%s viel terug op default: %s", key, lang, exc)
        return fallback


def render_email_content(content):
    from notifications import render_email
    if content.get("body_html") is not None:
        return render_email(
            content["title"], [], cta_text=content.get("cta_text"),
            cta_url=content.get("cta_url"), body_html=content["body_html"],
        )
    return render_email(
        content["title"], content.get("body_lines") or [],
        cta_text=content.get("cta_text"), cta_url=content.get("cta_url"),
    )


async def build_email(key, lang, context, db, fallback):
    content = await render_template(key, lang, context, db, fallback)
    return render_email_content(content), content["subject"]


async def list_templates(db):
    result = []
    for key, definition in DEFAULT_TEMPLATES.items():
        languages = {}
        for lang in ("nl", "fr"):
            if lang not in definition:
                continue
            default = definition[lang]
            override = await get_override(db, key, lang)
            languages[lang] = {
                "default": {
                    "title": default["title"],
                    "subject": default["subject"],
                    "body": default["body"],
                    "cta_text": default["cta_text"],
                },
                "override": override["content"] if override else None,
                "placeholders": [
                    {"key": name, **PLACEHOLDER_INFO[name]}
                    for name in default["placeholders"]
                ],
            }
        result.append({"key": key, "label": definition["label"], "languages": languages})
    return result


async def save_template(db, key, lang, content, admin_id):
    _definition(key, lang)
    cleaned = validate_content(key, lang, content)
    await db.email_template_overrides.update_one(
        {"key": key, "language": lang},
        {"$set": {
            "content": cleaned,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "updatedBy": admin_id,
        }},
        upsert=True,
    )
    return cleaned


async def reset_template(db, key, lang):
    _definition(key, lang)
    await db.email_template_overrides.delete_one({"key": key, "language": lang})


MONTHS = {
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
}


def _format_mail_date(value, lang):
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(str(value)).date()
    except ValueError:
        return str(value)
    return f"{parsed.day} {MONTHS[lang][parsed.month - 1]} {parsed.year}"


def _encode_component(value):
    return quote(str(value), safe="!'()*")


def _render_plain(value, context):
    return PLACEHOLDER_RE.sub(lambda match: str(context.get(match.group(1), "")), str(value or ""))


def _html_to_text(value):
    text = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h[23]>", "\n", value or "")
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


async def build_dropoff_mailto(key, report, db):
    definition = DEFAULT_TEMPLATES.get(key)
    if not definition:
        return ""
    meta = report.get("meta") or {}
    email = meta.get("offererEmail")
    if not email:
        return ""
    lang = "fr" if meta.get("language") == "fr" and "fr" in definition else "nl"
    recipient = meta.get("organisationName")
    if lang == "fr":
        greeting = f"Bonjour{(' ' + recipient) if recipient else ''},"
    else:
        greeting = f"Beste{(' ' + recipient) if recipient else ''},"
    listing_title = report.get("targetTitle") or "deze aanbieding"
    formatted = _format_mail_date(meta.get("deadline"), lang)
    if formatted:
        deadline_text = f" du {formatted}" if lang == "fr" else f" op {formatted}"
    else:
        deadline_text = ""
    context = {
        "greeting": greeting,
        "listing_title": listing_title,
        "deadline_text": deadline_text,
    }
    override = await get_override(db, key, lang)
    if override:
        rendered = render_override(key, lang, override["content"], context)
        subject = rendered["subject"]
        body = _html_to_text(rendered["body_html"])
    else:
        default = definition[lang]
        subject = _render_plain(default["subject"], context)
        body = _render_plain(default["body"], context)
    return f"mailto:{email}?subject={_encode_component(subject)}&body={_encode_component(body)}"
