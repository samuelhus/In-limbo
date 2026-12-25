"""Public contact form + newsletter subscription endpoints."""

import asyncio
import os
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Body, Query, Request
from fastapi.responses import HTMLResponse

import cloudinary.utils

from deps import db, now_iso, limiter
from models import ContactMessageCreate, NewsletterSubscribeCreate
from email_templates import build_email
from notifications import (
    notify_admins_contact_message, send_email,
    sync_to_resend_segment, RESEND_SEGMENT_NEWSLETTER_ID, FRONTEND_URL,
)

router = APIRouter()


@router.post("/contact")
@limiter.limit("5/minute")
async def submit_contact(request: Request, body: ContactMessageCreate = Body(...)):
    """Store a contact-form submission and email the In Limbo admins."""
    # Honeypot: als dit verborgen veld gevuld is, is het bijna zeker een bot.
    # We doen alsof het gelukt is — geen opslag, geen mail, geen foutmelding
    # die een spammer zou kunnen gebruiken om zijn aanpak bij te sturen.
    if body.website:
        return {"ok": True}

    doc = {
        "id": str(uuid.uuid4()),
        "name": body.name,
        "email": body.email.lower(),
        "message": body.message,
        "type": body.type,
        "photos": body.photos,
        "createdAt": now_iso(),
    }
    await db.contact_messages.insert_one(doc)
    asyncio.create_task(notify_admins_contact_message(
        db=db, name=body.name, email=body.email.lower(), message=body.message,
        msg_type=body.type, photos=body.photos,
    ))
    return {"ok": True}


@router.get("/contact/photo-signature")
@limiter.limit("10/minute")
async def contact_photo_signature(request: Request):
    """Cloudinary-signature voor foto's bij het publieke contactformulier.

    Anoniem bereikbaar (de melder heeft geen account), daarom: vaste map
    in-limbo/contact zodat deze uploads nooit bij listings/conversaties
    terechtkomen, en rate limiting tegen misbruik. Zelfde param-vorm als de
    authentieke signature-routes in routes/listings.py.
    """
    folder = "in-limbo/contact"
    timestamp = int(time.time())
    params = {"timestamp": timestamp, "folder": folder}
    signature = cloudinary.utils.api_sign_request(
        params, os.environ["CLOUDINARY_API_SECRET"]
    )
    return {
        "signature": signature,
        "timestamp": timestamp,
        "cloud_name": os.environ["CLOUDINARY_CLOUD_NAME"],
        "api_key": os.environ["CLOUDINARY_API_KEY"],
        "folder": folder,
    }


@router.post("/newsletter/subscribe")
@limiter.limit("5/minute")
async def newsletter_subscribe(request: Request, body: NewsletterSubscribeCreate = Body(...)):
    """Idempotent newsletter signup with double opt-in.

    The address is stored as `pending` and receives a confirmation link;
    only after confirming (see /newsletter/confirm) it lands in the Resend
    segment. Dit houdt scrapers en bots zonder werkende mailbox buiten de
    lijst, en levert bewijs van toestemming (AVG).
    """
    # Honeypot: zelfde patroon als het contactformulier — stilletjes slikken.
    if body.website:
        return {"ok": True}

    email = body.email.lower()
    existing = await db.newsletter_subscribers.find_one({"email": email})
    if existing and existing.get("status") == "confirmed":
        return {"ok": True}

    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=3)
    await db.newsletter_subscribers.update_one(
        {"email": email},
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "email": email,
                "createdAt": now_iso(),
            },
            "$set": {
                "status": "pending",
                "confirmToken": token,
                "confirmExpiresAt": expires.isoformat(),
                "resendSynced": False,
            },
        },
        upsert=True,
    )

    confirm_url = f"{FRONTEND_URL}/api/newsletter/confirm?token={token}"
    lang = "fr" if request.headers.get("accept-language", "").lower().startswith("fr") else "nl"
    if lang == "fr":
        fallback = {
            "title": "Confirmez votre inscription à la newsletter",
            "subject": "Confirmez votre inscription à la newsletter — In Limbo",
            "body_lines": [
                "Bonjour,",
                "Quelqu'un (espérons-le, vous) a inscrit cette adresse e-mail à la newsletter d'In Limbo.",
                "Cliquez sur le bouton ci-dessous pour confirmer votre inscription. Ce lien est valable 3 jours.",
                "Vous n'êtes pas à l'origine de cette demande ? Vous pouvez ignorer cet e-mail — rien ne sera envoyé à cette adresse.",
            ],
            "cta_text": "Confirmer mon inscription →",
            "cta_url": confirm_url,
        }
    else:
        fallback = {
            "title": "Bevestig je inschrijving op de nieuwsbrief",
            "subject": "Bevestig je inschrijving op de nieuwsbrief — In Limbo",
            "body_lines": [
                "Hallo,",
                "Iemand (hopelijk jij) heeft dit e-mailadres ingeschreven op de nieuwsbrief van In Limbo.",
                "Klik op de knop hieronder om je inschrijving te bevestigen. Deze link is 3 dagen geldig.",
                "Niet jij? Dan kan je deze mail negeren — er wordt dan niets naar dit adres verstuurd.",
            ],
            "cta_text": "Mijn inschrijving bevestigen →",
            "cta_url": confirm_url,
        }
    html, subject = await build_email("newsletter_confirmation", lang, {}, db, fallback)
    await send_email(email, subject, html, db=db)
    return {"ok": True}


_CONFIRM_PAGE_OK = """<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>In Limbo — Inschrijving bevestigd</title></head>
<body style="margin:0; padding:0; background:#F4F4F0; font-family:'Helvetica Neue', Arial, sans-serif; height:100vh; display:flex; align-items:center; justify-content:center;">
  <div style="max-width:520px; background:#fff; border-top:4px solid #34D399; padding:40px; text-align:center;">
    <h1 style="margin:0 0 16px 0; font-size:22px; color:#1A1A1A;">Bedankt! Je inschrijving is bevestigd.</h1>
    <p style="margin:0 0 8px 0; font-size:15px; color:#333;">Je ontvangt voortaan de nieuwsbrief van In Limbo.</p>
    <p style="margin:0; font-size:15px; color:#333;">Merci ! Votre inscription est confirmée — vous recevrez désormais notre newsletter.</p>
  </div>
</body></html>"""

_CONFIRM_PAGE_INVALID = """<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>In Limbo — Link ongeldig</title></head>
<body style="margin:0; padding:0; background:#F4F4F0; font-family:'Helvetica Neue', Arial, sans-serif; height:100vh; display:flex; align-items:center; justify-content:center;">
  <div style="max-width:520px; background:#fff; border-top:4px solid #F87171; padding:40px; text-align:center;">
    <h1 style="margin:0 0 16px 0; font-size:22px; color:#1A1A1A;">Deze link is ongeldig of verlopen.</h1>
    <p style="margin:0 0 8px 0; font-size:15px; color:#333;">Schrijf je opnieuw in op inlimbo.brussels om een nieuwe bevestigingsmail te ontvangen.</p>
    <p style="margin:0; font-size:15px; color:#333;">Ce lien est invalide ou expiré — inscrivez-vous à nouveau sur inlimbo.brussels.</p>
  </div>
</body></html>"""


@router.get("/newsletter/confirm")
async def newsletter_confirm(request: Request, token: str = Query("")):
    """Double opt-in bevestiging: zet het pending-adres op confirmed en sync
    het naar het Resend-nieuwsbriefsegment. Legacy-adressen (zonder status)
    werden al via de inhaalslag gesynchroniseerd."""
    doc = None
    if token:
        doc = await db.newsletter_subscribers.find_one({"confirmToken": token, "status": "pending"})
    expired = bool(doc and doc.get("confirmExpiresAt") and doc["confirmExpiresAt"] < now_iso())
    if not doc or expired:
        return HTMLResponse(_CONFIRM_PAGE_INVALID, status_code=200)

    await db.newsletter_subscribers.update_one(
        {"id": doc["id"]},
        {
            "$set": {"status": "confirmed", "confirmedAt": now_iso()},
            "$unset": {"confirmToken": "", "confirmExpiresAt": ""},
        },
    )
    synced = await sync_to_resend_segment(doc["email"], RESEND_SEGMENT_NEWSLETTER_ID)
    await db.newsletter_subscribers.update_one(
        {"id": doc["id"]}, {"$set": {"resendSynced": bool(synced)}}
    )
    return HTMLResponse(_CONFIRM_PAGE_OK)
