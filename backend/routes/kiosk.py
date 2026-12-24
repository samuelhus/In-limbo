"""Kiosk-mededelingen en admin-wachtwoordbeheer (zie prd/PRD_kiosk_modus.md §6.6/§6.7). Los van het
bestaande Meldingen-systeem (admin-alerts, zie CLAUDE.md-sectie "Notificaties
vs. Meldingen vs. Berichten") — een kiosk-mededeling gaat de andere richting
op: een admin stuurt een boodschap náár de kioskbezoekers (banner op /kiosk),
geen signaal náár de admin.
"""
from __future__ import annotations
import asyncio
import logging
import uuid

from fastapi import APIRouter, HTTPException, Depends
from pymongo import ReturnDocument

from deps import db, now_iso
from models import KioskMessageCreate, KioskMessageUpdate, KioskPasswordUpdate
from auth import get_admin_user, hash_password, verify_password

router = APIRouter()
logger = logging.getLogger(__name__)


def _serialize(doc: dict) -> dict:
    # Oude (eentalige) berichten hebben enkel `text` — als fallback voor beide
    # talen tonen, zodat bestaande kiosk-mededelingen blijven werken.
    text_nl = doc.get("text_nl") or doc.get("text", "")
    text_fr = doc.get("text_fr") or doc.get("text", "")
    return {
        "id": doc["id"],
        "type": doc["type"],
        "text_nl": text_nl,
        "text_fr": text_fr,
        "active": doc["active"],
        "createdAt": doc["createdAt"],
        "updatedAt": doc.get("updatedAt", doc["createdAt"]),
    }


@router.put("/admin/kiosk/password")
async def update_kiosk_password(body: KioskPasswordUpdate, admin: dict = Depends(get_admin_user)):
    admin_record = await db.users.find_one({"id": admin["id"]})
    if not admin_record or not verify_password(body.currentPassword, admin_record.get("passwordHash", "")):
        raise HTTPException(status_code=403, detail="Huidig admin-wachtwoord is onjuist")

    now = now_iso()
    password_hash = await asyncio.to_thread(hash_password, body.password)
    settings = await db.kiosk_settings.find_one_and_update(
        {"_id": "kiosk_auth"},
        {
            "$set": {
                "passwordHash": password_hash,
                "updatedAt": now,
                "updatedByAdminId": admin["id"],
            },
            "$setOnInsert": {"createdAt": now},
            "$inc": {"sessionVersion": 1},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    try:
        await db.kiosk_password_events.insert_one({
            "id": str(uuid.uuid4()),
            "adminId": admin["id"],
            "changedAt": now,
            "sessionVersion": settings["sessionVersion"],
        })
    except Exception:
        logger.warning("Kiosk-wachtwoord auditlog mislukt", exc_info=True)
    return {"ok": True}


@router.get("/kiosk/messages")
async def list_active_kiosk_messages():
    """Publiek/onbeveiligd (PRD §11, zelfde toegangsniveau als GET /news) —
    enkel actieve berichten, voor de banner op /kiosk. Geen rate-limit nodig
    (PRD §8): dit is een goedkope, kleine-collectie leesquery, geen typeahead."""
    docs = await db.kiosk_messages.find({"active": True}).sort("createdAt", -1).to_list(100)
    return [_serialize(d) for d in docs]


@router.get("/admin/kiosk/messages")
async def list_all_kiosk_messages(admin: dict = Depends(get_admin_user)):
    """Alle berichten (actief + inactief), voor het admin-beheertabblad."""
    docs = await db.kiosk_messages.find({}).sort("createdAt", -1).to_list(500)
    return [_serialize(d) for d in docs]


@router.post("/admin/kiosk/messages")
async def create_kiosk_message(body: KioskMessageCreate, admin: dict = Depends(get_admin_user)):
    now = now_iso()
    doc = {
        "id": str(uuid.uuid4()),
        "type": body.type,
        "text_nl": body.text_nl,
        "text_fr": body.text_fr,
        "active": body.active,
        "createdAt": now,
        "updatedAt": now,
    }
    await db.kiosk_messages.insert_one(doc)
    return _serialize(doc)


@router.patch("/admin/kiosk/messages/{message_id}")
async def update_kiosk_message(message_id: str, body: KioskMessageUpdate, admin: dict = Depends(get_admin_user)):
    doc = await db.kiosk_messages.find_one({"id": message_id})
    if not doc:
        raise HTTPException(404, "Bericht niet gevonden")
    update: dict = {"updatedAt": now_iso()}
    for f in ("type", "text_nl", "text_fr", "active"):
        val = getattr(body, f)
        if val is not None:
            update[f] = val
    await db.kiosk_messages.update_one({"id": message_id}, {"$set": update})
    updated = await db.kiosk_messages.find_one({"id": message_id})
    return _serialize(updated)


@router.delete("/admin/kiosk/messages/{message_id}")
async def delete_kiosk_message(message_id: str, admin: dict = Depends(get_admin_user)):
    res = await db.kiosk_messages.delete_one({"id": message_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Bericht niet gevonden")
    return {"ok": True}
