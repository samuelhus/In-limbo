"""Organisatie-CRM (admin-only): notities en tags bij organisaties.

Dient als intern geheugen tussen admins — niets hierin is publiek. De
publieke organisatie-endpoints (routes/organisations.py) snijden het
'tags'-veld weg, en notities staan in een eigen collectie die enkel via
deze admin-routes bereikbaar is.

Tags zijn losstaand opgeslagen (collectie 'orgTags', enkel NL-naam —
bewust niet dezelfde tags als nieuws/inspiratie, die zijn publiek en
tweetalig). Organisaties verwijzen enkel naar het tag-ID; bij verwijderen
van een tag wordt die overal uit bestaande organisaties gehaald, zodat er
nooit een weesverwijzing blijft hangen (zelfde patroon als routes/tags.py).
"""
from __future__ import annotations
import uuid

from fastapi import APIRouter, HTTPException, Depends

from deps import db, now_iso
from models import OrgTagCreate, OrgTagUpdate, OrgNoteCreate, OrgNoteUpdate
from auth import get_admin_user

router = APIRouter()


def _admin_display_name(admin: dict) -> str:
    name = " ".join(x for x in [admin.get("firstName"), admin.get("lastName")] if x).strip()
    return name or admin.get("username") or admin.get("email") or "Admin"


def _serialize_tag(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "name": doc["name"],
        "createdAt": doc["createdAt"],
    }


def _serialize_note(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "organisationId": doc["organisationId"],
        "authorId": doc.get("authorId"),
        "authorName": doc.get("authorName"),
        "text": doc["text"],
        "createdAt": doc["createdAt"],
        "updatedAt": doc.get("updatedAt"),
    }


# ---------- Tags ----------
@router.get("/admin/org-tags")
async def list_org_tags(admin: dict = Depends(get_admin_user)):
    """Alle org-tags, alfabetisch op naam."""
    docs = await db.org_tags.find({}).sort("name", 1).to_list(1000)
    return [_serialize_tag(d) for d in docs]


@router.post("/admin/org-tags")
async def create_org_tag(body: OrgTagCreate, admin: dict = Depends(get_admin_user)):
    # Dubbele namen (case-insensitive) weigeren — voorkomt per ongeluk
    # duplicaten in de taglijst die admins nadien manueel moeten opruimen.
    existing = await db.org_tags.find_one({"name": {"$regex": f"^{body.name}$", "$options": "i"}})
    if existing:
        raise HTTPException(400, f"Er bestaat al een tag met de naam '{body.name}'")
    now = now_iso()
    doc = {"id": str(uuid.uuid4()), "name": body.name, "createdAt": now}
    await db.org_tags.insert_one(doc)
    return _serialize_tag(doc)


@router.patch("/admin/org-tags/{tag_id}")
async def update_org_tag(tag_id: str, body: OrgTagUpdate, admin: dict = Depends(get_admin_user)):
    doc = await db.org_tags.find_one({"id": tag_id})
    if not doc:
        raise HTTPException(404, "Tag niet gevonden")
    update: dict = {}
    if body.name is not None:
        if body.name.lower() != doc["name"].lower():
            existing = await db.org_tags.find_one({"name": {"$regex": f"^{body.name}$", "$options": "i"}})
            if existing:
                raise HTTPException(400, f"Er bestaat al een tag met de naam '{body.name}'")
        update["name"] = body.name
    if update:
        update["updatedAt"] = now_iso()
        await db.org_tags.update_one({"id": tag_id}, {"$set": update})
    updated = await db.org_tags.find_one({"id": tag_id})
    return _serialize_tag(updated)


@router.delete("/admin/org-tags/{tag_id}")
async def delete_org_tag(tag_id: str, admin: dict = Depends(get_admin_user)):
    res = await db.org_tags.delete_one({"id": tag_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Tag niet gevonden")
    # Verwijder de tag ook overal uit bestaande organisaties, anders blijft
    # er een verwijzing naar een niet-bestaande tag hangen (weesverwijzing).
    await db.organisations.update_many({"tags": tag_id}, {"$pull": {"tags": tag_id}})
    return {"success": True}


# ---------- Notities ----------
async def _require_org(org_id: str) -> dict:
    org = await db.organisations.find_one({"id": org_id})
    if not org:
        raise HTTPException(404, "Organisatie niet gevonden")
    return org


@router.get("/admin/organisations/{org_id}/notes")
async def list_org_notes(org_id: str, admin: dict = Depends(get_admin_user)):
    await _require_org(org_id)
    docs = await db.org_notes.find({"organisationId": org_id}).sort("createdAt", -1).to_list(1000)
    return [_serialize_note(d) for d in docs]


@router.post("/admin/organisations/{org_id}/notes")
async def create_org_note(org_id: str, body: OrgNoteCreate, admin: dict = Depends(get_admin_user)):
    await _require_org(org_id)
    now = now_iso()
    doc = {
        "id": str(uuid.uuid4()),
        "organisationId": org_id,
        "authorId": admin.get("id"),
        "authorName": _admin_display_name(admin),
        "text": body.text,
        "createdAt": now,
    }
    await db.org_notes.insert_one(doc)
    return _serialize_note(doc)


@router.patch("/admin/organisations/{org_id}/notes/{note_id}")
async def update_org_note(org_id: str, note_id: str, body: OrgNoteUpdate, admin: dict = Depends(get_admin_user)):
    doc = await db.org_notes.find_one({"id": note_id, "organisationId": org_id})
    if not doc:
        raise HTTPException(404, "Notitie niet gevonden")
    await db.org_notes.update_one(
        {"id": note_id},
        {"$set": {"text": body.text, "updatedAt": now_iso()}},
    )
    updated = await db.org_notes.find_one({"id": note_id})
    return _serialize_note(updated)


@router.delete("/admin/organisations/{org_id}/notes/{note_id}")
async def delete_org_note(org_id: str, note_id: str, admin: dict = Depends(get_admin_user)):
    res = await db.org_notes.delete_one({"id": note_id, "organisationId": org_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Notitie niet gevonden")
    return {"success": True}
