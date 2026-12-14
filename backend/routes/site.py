"""Site-brede aankondigingsbanner: vakantie-, sluitings- of andere meldingen.

Eén enkele banner (geen historiek), beheerbaar in het admin-paneel (tab 'Site')
en publiek opgehaald door components/SiteBanner.jsx voor de balk bovenaan elke
pagina. Zelfde patroon als routes/kiosk.py: publieke leesroute + admin-CRUD,
maar hier volstaat één instellingendocument (key 'site_banner') in
site_settings — een banner is geen berichtenlijst.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from deps import db, now_iso, strip_mongo
from models import SiteBannerSettings
from auth import get_admin_user

router = APIRouter()

_KEY = "site_banner"


async def _get_doc() -> dict | None:
    return await db.site_settings.find_one({"key": _KEY})


def _serialize(doc: dict | None) -> dict:
    if not doc:
        return SiteBannerSettings().model_dump()
    return strip_mongo(doc)


@router.get("/banner")
async def get_public_banner():
    """Publiek (zelfde toegangsniveau als GET /kiosk/messages): enkel de
    actieve banner — of {enabled: false} wanneer er geen is."""
    doc = await _get_doc()
    if not doc or not doc.get("enabled"):
        return {"enabled": False}
    return strip_mongo(doc)


@router.get("/admin/banner")
async def get_admin_banner(admin: dict = Depends(get_admin_user)):
    """Volledige banner-instellingen voor het admin-tabblad (ook uit)."""
    return _serialize(await _get_doc())


@router.put("/admin/banner")
async def update_admin_banner(body: SiteBannerSettings, admin: dict = Depends(get_admin_user)):
    """Sla de banner op (enkelvoudig document — upsert)."""
    now = now_iso()
    update = body.model_dump()
    update["updatedAt"] = now
    await db.site_settings.update_one(
        {"key": _KEY},
        {
            "$set": update,
            "$setOnInsert": {"id": str(uuid.uuid4()), "key": _KEY, "createdAt": now},
        },
        upsert=True,
    )
    return _serialize(await _get_doc())
