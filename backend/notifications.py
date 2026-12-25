"""Notification & email helpers.

- create_notification: stores an in-app notification document in MongoDB.
- send_email: sends a transactional email via Resend (non-blocking). With a
  db handle, every send is counted per UTC-day; non-urgent mails are queued
  (email_queue collection) once the daily count passes RESEND_QUEUE_THRESHOLD
  and on a Resend 429, while a 429 also triggers an ntfy admin alert — at
  most one per day. Urgent mails (password reset) always send directly.

Both helpers fail soft — exceptions are logged but never raised to the caller,
so a downstream failure never breaks the core user flow (e.g. applying for a
listing must succeed even if e-mail dispatch fails).
"""
from __future__ import annotations
from email_templates import build_email

import asyncio
import logging
import os
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
import resend
from pymongo import ReturnDocument
from resend.exceptions import RateLimitError

logger = logging.getLogger(__name__)

resend.api_key = os.environ.get("RESEND_API_KEY", "")
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")
RESEND_API_KEY_ENV = os.environ.get("RESEND_API_KEY", "")
RESEND_SEGMENT_NEWSLETTER_ID = os.environ.get("RESEND_SEGMENT_NEWSLETTER_ID", "")  # segment "Nieuwsbrief"
RESEND_SEGMENT_USERS_ID = os.environ.get("RESEND_SEGMENT_USERS_ID", "")  # segment "Gebruikers": alle platformgebruikers
# Vast e-mailadres dat altijd een kopie krijgt van contactformulier-berichten,
# los van welke gebruikers de rol "admin" hebben. Handig tijdens de testfase
# of als er (nog) geen admin-accounts in de database staan.
CONTACT_FALLBACK_EMAIL = os.environ.get("CONTACT_FALLBACK_EMAIL", "info@inlimbo.brussels").strip()
# CC op contactformulier-mails (archiefkopie), zie notify_admins_contact_message
CONTACT_CC_EMAIL = os.environ.get("CONTACT_CC_EMAIL", "info@inlimbo.brussels").strip()

# ntfy push-notificaties (self-hosted, zie docker-compose.yml). NTFY_URL wijst
# naar de publieke ntfy-server (bv. https://ntfy.inlimbo.brussels), NTFY_TOPIC
# is een lange, moeilijk te raden topic-naam (het topic is publiek leesbaar,
# de topic-naam zelf is de enige bescherming).
NTFY_URL = os.environ.get("NTFY_URL", "").rstrip("/")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
# Aparte topic/feed specifiek voor nieuwe-aanbieding-meldingen. Valt terug op de
# hoofd-topic als deze niet apart is ingesteld (dan komt alles op één feed terecht).
NTFY_TOPIC_LISTINGS = os.environ.get("NTFY_TOPIC_LISTINGS", NTFY_TOPIC)

# Dagelijkse e-mailquota (Resend free plan = 100 mails/dag). Enkel voor de
# waarschuwingstekst; de detectie zelf gebeurt op de 429-antwoorden van Resend.
# Leeg of ongeldig in de env (docker-compose zet ontbrekende vars als lege
# string) valt terug op de default — een crash bij het opstarten is er nooit.
def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip())
    except ValueError:
        return default


RESEND_DAILY_LIMIT = _env_int("RESEND_DAILY_LIMIT", 100)
# Drempel waarop niet-dringende mails in de wachtrij gaan i.p.v. direct te
# worden verstuurd: de marge tot de daglimiet blijft vrij voor dringende
# mails (wachtwoord-reset e.d.), die de wachtrij altijd overslaan.
RESEND_QUEUE_THRESHOLD = _env_int("RESEND_QUEUE_THRESHOLD", 96)
# Wachtrij-mails ouder dan dit aantal uur vervallen (transactionele mails
# zijn hun nut voorbij na een dag of twee).
EMAIL_QUEUE_MAX_AGE_HOURS = 48


def _utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


async def _email_sent_today(db) -> int:
    """Aantal vandaag al verstuurde e-mails (0 bij leesfout — dan niet uitstellen)."""
    try:
        doc = await db.email_daily_stats.find_one({"_id": _utc_today()}, {"sent": 1})
        return (doc or {}).get("sent") or 0
    except Exception as e:
        logger.warning("Dagteller lezen mislukt: %s", e)
        return 0


async def _should_queue_email(db) -> bool:
    try:
        return await _email_sent_today(db) >= RESEND_QUEUE_THRESHOLD
    except Exception as e:
        logger.warning("Wachtrij-drempelcheck mislukt: %s", e)
        return False


async def _enqueue_email(
    db,
    to_email: str,
    subject: str,
    html_content: str,
    reply_to: Optional[list[str]] = None,
    cc: Optional[list[str]] = None,
) -> None:
    """Plaats een mail in de wachtrij; flush_email_queue verstuurt hem later."""
    try:
        await db.email_queue.insert_one({
            "id": str(uuid.uuid4()),
            "to": to_email,
            "subject": subject,
            "html": html_content,
            "replyTo": reply_to,
            "cc": cc,
            "attempts": 0,
            "enqueuedAt": datetime.now(timezone.utc).isoformat(),
        })
    except Exception as e:
        logger.warning("E-mail in wachtrij zetten mislukt (%s → %s): %s", subject, to_email, e)


async def _record_email_sent(db) -> None:
    """Tel één succesvol verstuurde e-mail bij in de dagelijkse statistiek."""
    try:
        await db.email_daily_stats.update_one(
            {"_id": _utc_today()},
            {"$inc": {"sent": 1}},
            upsert=True,
        )
    except Exception as e:
        logger.warning("E-mail-dagteller bijwerken mislukt: %s", e)


async def _handle_email_rate_limit(db, error_type: str) -> None:
    """Registreer een door Resend geweigerde mail (429) en ping ntfy, max 1×/dag.

    De vlag `alerted` wordt bij de eerste 429 van de dag gezet; de
    find_one_and_update met return_document=BEFORE geeft het document van
    vóór die update terug, zodat precies één gelijktijdige send de alert stuurt.
    """
    try:
        prev = await db.email_daily_stats.find_one_and_update(
            {"_id": _utc_today()},
            {
                "$inc": {"rateLimited": 1},
                "$set": {"alerted": True},
            },
            upsert=True,
            return_document=ReturnDocument.BEFORE,
        )
        if prev and prev.get("alerted"):
            return
        rate_limited = ((prev or {}).get("rateLimited") or 0) + 1
        sent = (prev or {}).get("sent") or 0
        await notify_ntfy(
            title="E-maillimiet Resend bereikt",
            message=(
                f"Resend weigerde een e-mail ({error_type}). "
                f"Vandaag verzonden: {sent} (limiet {RESEND_DAILY_LIMIT}), "
                f"geweigerd: {rate_limited}. Niet-dringende mails gaan in de "
                f"wachtrij; dringende mails (wachtwoord-reset) kunnen verloren gaan."
            ),
            priority="high",
            tags=["warning"],
        )
    except Exception as e:
        logger.warning("Rate-limit-alert mislukt: %s", e)


def pick_lang(user: Optional[dict]) -> str:
    """Voorkeurstaal van een gebruiker ('nl' of 'fr'), met 'nl' als terugval."""
    return (user or {}).get("preferredLanguage") or "nl"

LOGO_URL = (
    "https://res.cloudinary.com/dbjizykvb/image/upload/v1782338137/logoil_uoqeoo.png"
)


async def create_notification(
    db,
    user_id: str,
    n_type: str,
    message: str,
    listing_id: Optional[str] = None,
    listing_title: Optional[str] = None,
) -> None:
    """Insert an in-app notification."""
    try:
        doc = {
            "id": str(uuid.uuid4()),
            "userId": user_id,
            "type": n_type,
            "message": message,
            "listingId": listing_id,
            "listingTitle": listing_title,
            "read": False,
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }
        await db.notifications.insert_one(doc)
    except Exception as e:
        logger.warning("Notification insert failed: %s", e)


def render_email(
    title: str,
    body_lines: list[str] | None = None,
    cta_text: Optional[str] = None,
    cta_url: Optional[str] = None,
    *,
    body_html: str | None = None,
) -> str:
    """Render a basic transactional email with inline-styled HTML."""
    if body_html is None:
        body_html = "".join(
            f'<p style="margin:0 0 16px 0; font-size:15px; line-height:1.55; color:#333;">{line}</p>'
            for line in body_lines or []
        )
    cta_html = ""
    if cta_text and cta_url:
        cta_html = f"""
        <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:24px 0 0 0;">
          <tr><td>
            <a href="{cta_url}" style="display:inline-block; background:#1A1A1A; color:#fff; text-decoration:none; padding:14px 28px; font-size:14px; font-weight:600; letter-spacing:0.05em;">
              {cta_text}
            </a>
          </td></tr>
        </table>
        """
    return f"""
<!DOCTYPE html>
<html><body style="margin:0; padding:0; background:#F4F4F0; font-family: 'Helvetica Neue', Arial, sans-serif;">
  <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="background:#F4F4F0; padding:40px 20px;">
    <tr><td align="center">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="600" style="max-width:600px; background:#fff; border-top:4px solid #34D399;">
        <tr><td style="padding:32px 40px 0 40px;">
          <img src="{LOGO_URL}" alt="in—limbo" style="height:32px; display:block;" />
        </td></tr>
        <tr><td style="padding:32px 40px 40px 40px;">
          <h1 style="margin:0 0 20px 0; font-size:22px; font-weight:700; color:#1A1A1A; letter-spacing:-0.01em;">
            {title}
          </h1>
          {body_html}
          {cta_html}
        </td></tr>
        <tr><td style="padding:24px 40px; border-top:1px solid #E5E5E0; background:#FAFAF7;">
          <p style="margin:0; font-size:12px; color:#888; letter-spacing:0.05em;">
            In Limbo · Brussel
          </p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>
""".strip()


async def send_email(
    to_email: str,
    subject: str,
    html_content: str,
    reply_to: Optional[list[str]] = None,
    cc: Optional[list[str]] = None,
    db=None,
    urgent: bool = False,
) -> bool:
    """Send a transactional email via Resend. Fails soft.

    reply_to: antwoorden in de mailclient gaan naar dit adres i.p.v. de
    afzender (noreply) — bv. het adres van een contactformulier-verzender.
    cc: extra kopijontvangers; gelijke adressen als to_email worden overgeslagen.
    db: optionele Motor-database; meegegeven wordt elke verzending geteld in
    de dagelijkse statistiek en gaat een Resend 429 naar de wachtrij plus één
    ntfy-alert per dag.
    urgent: slaat de wachtrij over (wachtwoord-reset e.d.) — deze mails gaan
    altijd direct de deur uit, ook dicht bij de daglimiet.
    Returns True als de mail direct verstuurd (of definitief mislukt) is,
    False als hij in de wachtrij is geplaatst voor later.
    """
    if not to_email or not resend.api_key:
        return True
    if db and not urgent and await _should_queue_email(db):
        await _enqueue_email(db, to_email, subject, html_content, reply_to, cc)
        logger.info(
            "E-mail uitgesteld naar wachtrij (dagquota nadert): %s → %s", subject, to_email
        )
        return False
    try:
        params = {
            "from": SENDER_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_content,
        }
        if reply_to:
            reply_to_filtered = [r for r in reply_to if r and r.lower() != to_email.lower()]
            if reply_to_filtered:
                params["reply_to"] = reply_to_filtered
        if cc:
            cc_filtered = [c for c in cc if c and c.lower() != to_email.lower()]
            if cc_filtered:
                params["cc"] = cc_filtered
        await asyncio.to_thread(resend.Emails.send, params)
        if db:
            await _record_email_sent(db)
        return True
    except RateLimitError as e:
        if db:
            await _handle_email_rate_limit(db, getattr(e, "error_type", "") or "rate_limit")
            if not urgent:
                await _enqueue_email(db, to_email, subject, html_content, reply_to, cc)
                return False
        logger.warning(
            "Resend rate limit bereikt (%s → %s): %s", subject, to_email, e
        )
        return True
    except Exception as e:
        logger.warning("Resend email failed (%s → %s): %s", subject, to_email, e)
        return True


async def notify_ntfy(
    title: str,
    message: str,
    priority: str = "default",
    tags: Optional[list[str]] = None,
    click_url: Optional[str] = None,
    topic: Optional[str] = None,
) -> None:
    """Stuur een ntfy push-notificatie. Fails soft (nooit een fout doorgeven aan de caller).

    priority: "min" | "low" | "default" | "high" | "urgent"
    tags: ntfy-emoji-tags, bv. ["warning"], ["tada"], ["rotating_light"]
    topic: optionele specifieke feed/topic (bv. NTFY_TOPIC_LISTINGS). Standaard NTFY_TOPIC.
    """
    target_topic = topic or NTFY_TOPIC
    if not NTFY_URL or not target_topic:
        return
    try:
        headers = {"Title": title, "Priority": priority}
        if tags:
            headers["Tags"] = ",".join(tags)
        if click_url:
            headers["Click"] = click_url
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(
                f"{NTFY_URL}/{target_topic}",
                content=message.encode("utf-8"),
                headers=headers,
            )
    except Exception as e:
        logger.warning("ntfy notification failed (%s): %s", title, e)


async def maybe_send_email(
    db,
    user_id: str,
    preference_key: str,
    to_email: Optional[str],
    subject: str,
    html_content: str,
) -> None:
    """Respect user emailPreferences; default is True if missing or unset."""
    if not to_email:
        return
    try:
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "emailPreferences": 1})
        prefs = (user or {}).get("emailPreferences") or {}
        if prefs.get(preference_key) is False:
            return
        await send_email(to_email, subject, html_content, db=db)
    except Exception as e:
        logger.warning("maybe_send_email failed: %s", e)


async def purge_old_notifications(db, days: int = 30) -> int:
    """Delete notifications older than `days`."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    res = await db.notifications.delete_many({"createdAt": {"$lt": cutoff}})
    return res.deleted_count


async def purge_old_email_stats(db, days: int = 90) -> int:
    """Delete daily email-count documents older than `days` (id = YYYY-MM-DD)."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    res = await db.email_daily_stats.delete_many({"_id": {"$lt": cutoff}})
    return res.deleted_count


async def sync_to_resend_segment(email: str, segment_id: str) -> bool:
    """Add a contact to a specific Resend segment. Fails soft.

    Resend werkt sinds november 2025 met globale contacts + segments (de oude
    audiences zijn deprecated): eerst het contact aanmaken (idempotent — een
    e-mailadres is één contact, ongeacht in hoeveel segmenten het zit), daarna
    aan het segment koppelen. No-ops (returns False) if RESEND_API_KEY or
    segment_id is not configured. On API failure logs a warning and returns
    False. Returns True only on successful API confirmation.
    """
    if not email or not RESEND_API_KEY_ENV or not segment_id:
        return False
    headers = {
        "Authorization": f"Bearer {RESEND_API_KEY_ENV}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as cli:
            created = await cli.post(
                "https://api.resend.com/contacts",
                json={"email": email}, headers=headers,
            )
            if created.status_code not in (200, 201):
                logger.warning(
                    "Resend-contact-aanmaak non-2xx voor %s: %s %s",
                    email, created.status_code, created.text[:200],
                )
                return False
            added = await cli.post(
                f"https://api.resend.com/contacts/{email}/segments/{segment_id}",
                headers=headers,
            )
        if added.status_code in (200, 201):
            return True
        logger.warning(
            "Resend-segment-sync non-2xx voor %s (segment %s): %s %s",
            email, segment_id, added.status_code, added.text[:200],
        )
        return False
    except Exception as e:
        logger.warning("Resend-segment-sync mislukt voor %s: %s", email, e)
        return False


async def sync_user_to_resend(db, user_id: str, email: str) -> None:
    """Sync één nieuwe gebruiker naar het 'Gebruikers'-segment (technische platform-info,
    alle gebruikers ongeacht rol). Fire-and-forget vanuit de registratie-routes —
    faalt zacht, blokkeert nooit de registratie zelf."""
    synced = await sync_to_resend_segment(email, RESEND_SEGMENT_USERS_ID)
    await db.users.update_one({"id": user_id}, {"$set": {"userResendSynced": bool(synced)}})


async def backfill_resend(db) -> dict:
    """Idempotente inhaalslag: synct alle bestaande, nog niet gesynchroniseerde
    nieuwsbrief-abonnees én platformgebruikers naar hun respectievelijke
    Resend-segment. No-ops volledig als RESEND_API_KEY of de segment-ids niet
    zijn ingesteld — dus veilig om bij elke opstart te draaien; zodra de
    segment-ids wél zijn ingesteld, haalt de eerstvolgende herstart alles
    automatisch in. De velden resendSynced/userResendSynced zijn nieuw: de
    eerste run na de MailerLite-migratie syncet dus iedereen één keer opnieuw
    (idempotent — een e-mailadres telt als één contact, ongeacht segmenten).
    """
    if not RESEND_API_KEY_ENV:
        return {"skipped": True}

    newsletter_synced = 0
    if RESEND_SEGMENT_NEWSLETTER_ID:
        # status $ne pending: confirmed én legacy-adressen (zonder statusveld)
        # synchroniseren; dubbele-opt-in-pendings wachten op hun bevestiging.
        async for sub in db.newsletter_subscribers.find(
            {"resendSynced": {"$ne": True}, "status": {"$ne": "pending"}}
        ):
            ok = await sync_to_resend_segment(sub["email"], RESEND_SEGMENT_NEWSLETTER_ID)
            if ok:
                await db.newsletter_subscribers.update_one(
                    {"id": sub["id"]}, {"$set": {"resendSynced": True}}
                )
                newsletter_synced += 1

    users_synced = 0
    if RESEND_SEGMENT_USERS_ID:
        async for u in db.users.find({"userResendSynced": {"$ne": True}}):
            ok = await sync_to_resend_segment(u["email"], RESEND_SEGMENT_USERS_ID)
            if ok:
                await db.users.update_one(
                    {"id": u["id"]}, {"$set": {"userResendSynced": True}}
                )
                users_synced += 1

    return {"skipped": False, "newsletter_synced": newsletter_synced, "users_synced": users_synced}


CONTACT_TYPE_LABELS = {
    "aanbieden": "Materiaal aanbieden",
    "vraag": "Vraag of idee",
    "andere": "Andere",
}


async def notify_admins_contact_message(
    db, name: str, email: str, message: str,
    msg_type: str = "vraag", photos: Optional[list] = None,
) -> None:
    """Notify about a new public contact-form submission.

    E-mail gaat uitsluitend naar CONTACT_FALLBACK_EMAIL (vast adres). Admins
    krijgen nog wel een in-app notificatie in het admin-panel, maar geen
    aparte e-mail meer — zo komt er maar één mail binnen per bericht.
    Foto's (Cloudinary-URLs, geüpload vóór het versturen) worden als klikbare
    links in de mail opgenomen — geen echte bijlagen, zoals afgesproken.
    """
    safe_msg = (message or "").replace("\n", "<br/>")
    type_label = CONTACT_TYPE_LABELS.get(msg_type, msg_type)
    safe_email = email.replace('"', "&quot;")
    mailto_reply = f"mailto:{safe_email}?subject={urllib.parse.quote(f'Re: contactbericht {name}')}"
    body_lines = [
        f"<strong>{name}</strong> ({email}) heeft een bericht achtergelaten via /contact.",
        f"<strong>Type:</strong> {type_label}",
        f"<em>{safe_msg}</em>",
        f'<a href="{mailto_reply}" style="color:#1A1A1A; font-weight:600;">Direct antwoorden aan {name} →</a>',
    ]
    for i, url in enumerate(photos or [], start=1):
        safe_url = url.replace('"', "&quot;")
        body_lines.append(
            f'Foto {i}: <a href="{safe_url}" target="_blank" rel="noopener noreferrer">'
            f'<img src="{safe_url}" width="160" alt="foto {i}" style="border:0;"/>'
            f'</a>'
        )
    in_app = f"Nieuw contactbericht ({type_label}) van {name} ({email})"
    if photos:
        in_app += f" — {len(photos)} foto('s)"
    fallback = {
        "title": "Nieuw contactbericht",
        "subject": f"Contactbericht: {name}",
        "body_lines": body_lines,
        "cta_text": None,
        "cta_url": None,
    }
    email_html, subject = await build_email(
        "contact_message", "nl",
        {
            "contact_name": name,
            "contact_email": email,
            "contact_type": type_label,
            "contact_message": message,
            "reply_link": body_lines[3],
            "photos": "".join(body_lines[4:]),
        },
        db, fallback,
    )

    if CONTACT_FALLBACK_EMAIL:
        await send_email(
            to_email=CONTACT_FALLBACK_EMAIL,
            subject=subject,
            html_content=email_html,
            # Reply in de mailclient gaat naar de verzender, niet naar noreply;
            # info@ krijgt een kopij (archief) —zelfde adres als to wordt overgeslagen.
            reply_to=[email],
            db=db,
            cc=[CONTACT_CC_EMAIL] if CONTACT_CC_EMAIL else None,
        )
    else:
        logger.warning(
            "notify_admins_contact_message: CONTACT_FALLBACK_EMAIL niet ingesteld, geen e-mail verstuurd"
        )

    try:
        admins = await db.users.find(
            {"role": "admin"},
            {"_id": 0, "id": 1},
        ).to_list(None)
        for admin in admins:
            await create_notification(
                db=db,
                user_id=admin["id"],
                n_type="contact_message",
                message=in_app,
            )
    except Exception as e:
        logger.warning("notify_admins_contact_message failed: %s", e)


async def notify_admins_new_registration(
    db,
    new_user_firstName: str,
    new_user_lastName: str,
    new_user_email: str,
    org_name: str,
    registration_type: str,  # "new-org" of "existing-org"
) -> None:
    """Stuur in-app notificatie + e-mail naar alle admins bij nieuwe registratie."""
    try:
        admins = await db.users.find(
            {"role": "admin"},
            {"_id": 0, "id": 1, "email": 1, "firstName": 1},
        ).to_list(None)

        if not admins:
            logger.warning("notify_admins_new_registration: geen admins gevonden")
            return

        type_label = "nieuwe organisatie" if registration_type == "new-org" else "bestaande organisatie"
        full_name = f"{new_user_firstName} {new_user_lastName}".strip()
        message = (
            f"{full_name} heeft zich geregistreerd bij {org_name} "
            f"({type_label}) en wacht op validatie."
        )
        admin_url = f"{FRONTEND_URL}/admin"
        fallback = {
            "title": "Nieuwe registratie",
            "subject": f"Nieuwe registratie: {full_name} ({org_name})",
            "body_lines": [
                f"<strong>{full_name}</strong> ({new_user_email}) heeft zich "
                f"geregistreerd bij <strong>{org_name}</strong> ({type_label}).",
                "Deze gebruiker wacht op validatie in het admin panel.",
            ],
            "cta_text": "Bekijk admin panel →",
            "cta_url": admin_url,
        }
        email_html, subject = await build_email(
            "new_registration", "nl",
            {
                "full_name": full_name,
                "user_email": new_user_email,
                "org_name": org_name,
                "registration_type": type_label,
            },
            db, fallback,
        )

        for admin in admins:
            await create_notification(
                db=db,
                user_id=admin["id"],
                n_type="new_registration",
                message=message,
            )

        # E-mail gaat enkel naar het vaste admin-adres, niet naar elke admin
        # afzonderlijk (in-app notificaties hierboven gaan wel naar alle admins).
        if CONTACT_FALLBACK_EMAIL:
            await send_email(
                to_email=CONTACT_FALLBACK_EMAIL,
                subject=subject,
                html_content=email_html,
                db=db,
            )
        else:
            logger.warning(
                "notify_admins_new_registration: CONTACT_FALLBACK_EMAIL niet ingesteld, geen e-mail verstuurd"
            )

        await notify_ntfy(
            title="Nieuwe registratie",
            message=message,
            priority="default",
            tags=["bust_in_silhouette"],
            click_url=admin_url,
        )
    except Exception as e:
        logger.warning("notify_admins_new_registration failed: %s", e)
