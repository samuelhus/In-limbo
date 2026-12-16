"""Public contact form + newsletter subscription endpoints."""

import asyncio
import os
import time
import uuid
from fastapi import APIRouter, Body, Request

import cloudinary.utils

from deps import db, now_iso, limiter
from models import ContactMessageCreate, NewsletterSubscribeCreate
from notifications import notify_admins_contact_message, sync_to_resend_audience, RESEND_AUDIENCE_NEWSLETTER_ID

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
    """Idempotent newsletter signup. Stores locally, attempts Resend-audience sync if configured."""
    email = body.email.lower()
    synced = await sync_to_resend_audience(email, RESEND_AUDIENCE_NEWSLETTER_ID)
    await db.newsletter_subscribers.update_one(
        {"email": email},
        {
            "$setOnInsert": {
                "id": str(uuid.uuid4()),
                "email": email,
                "createdAt": now_iso(),
            },
            "$set": {"resendSynced": bool(synced)},
        },
        upsert=True,
    )
    return {"ok": True}
