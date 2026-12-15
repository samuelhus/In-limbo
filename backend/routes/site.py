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
from models import SiteBannerSettings, SiteContactInfo, SiteFeatures
from auth import get_admin_user

router = APIRouter()

_KEY = "site_banner"
_CONTACT_KEY = "contact_info"
_FEATURES_KEY = "site_features"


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


@router.get("/contact-info")
async def get_public_contact_info():
    """Publiek: het contactinfoblok per taal (leeg wanneer de admin nog niets
    opgeslagen heeft — de frontend valt dan terug op de standaardwaarden)."""
    doc = await db.site_settings.find_one({"key": _CONTACT_KEY})
    if not doc:
        return SiteContactInfo().model_dump()
    return strip_mongo(doc)


@router.get("/admin/contact-info")
async def get_admin_contact_info(admin: dict = Depends(get_admin_user)):
    doc = await db.site_settings.find_one({"key": _CONTACT_KEY})
    if not doc:
        return SiteContactInfo().model_dump()
    return strip_mongo(doc)


@router.put("/admin/contact-info")
async def update_admin_contact_info(body: SiteContactInfo, admin: dict = Depends(get_admin_user)):
    """Sla het contactinfoblok op (enkelvoudig document — upsert)."""
    now = now_iso()
    update = body.model_dump()
    update["updatedAt"] = now
    await db.site_settings.update_one(
        {"key": _CONTACT_KEY},
        {
            "$set": update,
            "$setOnInsert": {"id": str(uuid.uuid4()), "key": _CONTACT_KEY, "createdAt": now},
        },
        upsert=True,
    )
    return strip_mongo(await db.site_settings.find_one({"key": _CONTACT_KEY}))


async def _get_features_doc() -> dict | None:
    return await db.site_settings.find_one({"key": _FEATURES_KEY})


def _serialize_features(doc: dict | None) -> dict:
    if not doc:
        return SiteFeatures().model_dump()
    return strip_mongo(doc)


@router.get("/features")
async def get_public_features():
    """Publiek: functievlaggen die de frontend nodig heeft (bv. of de
    dark mode-toggle in de Header zichtbaar is)."""
    return _serialize_features(await _get_features_doc())


@router.get("/admin/features")
async def get_admin_features(admin: dict = Depends(get_admin_user)):
    """Volledige functievlaggen voor het admin-tabblad."""
    return _serialize_features(await _get_features_doc())


@router.put("/admin/features")
async def update_admin_features(body: SiteFeatures, admin: dict = Depends(get_admin_user)):
    """Sla de functievlaggen op (enkelvoudig document — upsert)."""
    now = now_iso()
    update = body.model_dump()
    update["updatedAt"] = now
    await db.site_settings.update_one(
        {"key": _FEATURES_KEY},
        {
            "$set": update,
            "$setOnInsert": {"id": str(uuid.uuid4()), "key": _FEATURES_KEY, "createdAt": now},
        },
        upsert=True,
    )
    return _serialize_features(await _get_features_doc())
