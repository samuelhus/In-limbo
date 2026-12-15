"""Admin-CRM (admin-only): notities en tags bij organisaties én donateurs.

Dient als intern geheugen tussen admins — niets hierin is publiek. De
publieke organisatie-endpoints (routes/organisations.py) snijden het
'tags'-veld weg, en notities staan in een eigen collectie die enkel via
deze admin-routes bereikbaar is. De tags van een donateur staan bewust
NIET op het users-document (auth/me geeft dat terug aan de donateur
zelf) maar in de losse 'crm_user_tags'-koppeltabel.

Notities leven in één collectie 'crm_notes' met subjectType 'org' of
'user' (subjectId = organisatie- respectievelijk gebruiker-ID).
Migratie: oude 'org_notes'-documenten (van vóór de donateur-uitbreiding)
worden eenmalig en idempotent gekopieerd naar 'crm_notes' bij opstart
(zie migrate_legacy_org_notes, aangeroepen in server.startup).

Tags zijn losstaand opgeslagen (collectie 'org_tags', enkel NL-naam —
bewust niet dezelfde tags als nieuws/inspiratie, die zijn publiek en
tweetalig) en worden gedeeld door organisaties en donateurs. Bij
verwijderen van een tag wordt die overal opgeruimd, zodat er nooit een
weesverwijzing blijft hangen (zelfde patroon als routes/tags.py).
"""
from __future__ import annotations
import uuid

from fastapi import APIRouter, HTTPException, Depends

from deps import db, now_iso
from models import OrgTagCreate, OrgTagUpdate, OrgNoteCreate, OrgNoteUpdate
from auth import get_admin_user

router = APIRouter()

_SUBJECT_TYPES = ("org", "user")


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
        "subjectType": doc.get("subjectType"),
        "subjectId": doc.get("subjectId"),
        "authorId": doc.get("authorId"),
        "authorName": doc.get("authorName"),
        "text": doc["text"],
        "createdAt": doc["createdAt"],
        "updatedAt": doc.get("updatedAt"),
    }


async def migrate_legacy_org_notes() -> None:
    """Eenmalige, idempotente migratie: 'org_notes'-documenten (collectie
    van vóór de donateur-uitbreiding) kopiëren naar 'crm_notes' als ze er
    nog niet in zitten. De oude collectie blijft als archief staan."""
    existing_ids = {d["id"] async for d in db.crm_notes.find({}, {"id": 1})}
    async for doc in db.org_notes.find({}):
        if doc.get("id") in existing_ids:
            continue
        if not doc.get("organisationId"):
            continue
        await db.crm_notes.insert_one({
            "id": doc["id"],
            "subjectType": "org",
            "subjectId": doc["organisationId"],
            "authorId": doc.get("authorId"),
            "authorName": doc.get("authorName"),
            "text": doc["text"],
            "createdAt": doc["createdAt"],
            "updatedAt": doc.get("updatedAt"),
        })


# ---------- Tags ----------
@router.get("/admin/org-tags")
async def list_org_tags(admin: dict = Depends(get_admin_user)):
    """Alle CRM-tags, alfabetisch op naam (gedeeld door orgs en donateurs)."""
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
    # Verwijder de tag overal, anders blijft er een verwijzing naar een
    # niet-bestaande tag hangen (weesverwijzing).
    await db.organisations.update_many({"tags": tag_id}, {"$pull": {"tags": tag_id}})
    await db.crm_user_tags.update_many({"tagIds": tag_id}, {"$pull": {"tagIds": tag_id}})
    return {"success": True}


# ---------- Notities ----------
async def _require_subject(subject_type: str, subject_id: str) -> dict:
    if subject_type == "org":
        subject = await db.organisations.find_one({"id": subject_id})
        if not subject:
            raise HTTPException(404, "Organisatie niet gevonden")
        return subject
    subject = await db.users.find_one({"id": subject_id})
    if not subject:
        raise HTTPException(404, "Gebruiker niet gevonden")
    if subject.get("role") != "donateur":
        raise HTTPException(404, "Notities zijn enkel beschikbaar voor donateurs")
    return subject


async def _list_notes(subject_type: str, subject_id: str) -> list:
    docs = await db.crm_notes.find({"subjectType": subject_type, "subjectId": subject_id}) \
        .sort("createdAt", -1).to_list(1000)
    return [_serialize_note(d) for d in docs]


async def _create_note(subject_type: str, subject_id: str, body: OrgNoteCreate, admin: dict) -> dict:
    doc = {
        "id": str(uuid.uuid4()),
        "subjectType": subject_type,
        "subjectId": subject_id,
        "authorId": admin.get("id"),
        "authorName": _admin_display_name(admin),
        "text": body.text,
        "createdAt": now_iso(),
    }
    await db.crm_notes.insert_one(doc)
    return _serialize_note(doc)


async def _update_note(subject_type: str, subject_id: str, note_id: str, body: OrgNoteUpdate) -> dict:
    doc = await db.crm_notes.find_one({"id": note_id, "subjectType": subject_type, "subjectId": subject_id})
    if not doc:
        raise HTTPException(404, "Notitie niet gevonden")
    await db.crm_notes.update_one(
        {"id": note_id},
        {"$set": {"text": body.text, "updatedAt": now_iso()}},
    )
    updated = await db.crm_notes.find_one({"id": note_id})
    return _serialize_note(updated)


async def _delete_note(subject_type: str, subject_id: str, note_id: str) -> dict:
    res = await db.crm_notes.delete_one({"id": note_id, "subjectType": subject_type, "subjectId": subject_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Notitie niet gevonden")
    return {"success": True}


# --- Notities bij organisaties ---
@router.get("/admin/organisations/{org_id}/notes")
async def list_org_notes(org_id: str, admin: dict = Depends(get_admin_user)):
    await _require_subject("org", org_id)
    return await _list_notes("org", org_id)


@router.post("/admin/organisations/{org_id}/notes")
async def create_org_note(org_id: str, body: OrgNoteCreate, admin: dict = Depends(get_admin_user)):
    await _require_subject("org", org_id)
    return await _create_note("org", org_id, body, admin)


@router.patch("/admin/organisations/{org_id}/notes/{note_id}")
async def update_org_note(org_id: str, note_id: str, body: OrgNoteUpdate, admin: dict = Depends(get_admin_user)):
    return await _update_note("org", org_id, note_id, body)


@router.delete("/admin/organisations/{org_id}/notes/{note_id}")
async def delete_org_note(org_id: str, note_id: str, admin: dict = Depends(get_admin_user)):
    return await _delete_note("org", org_id, note_id)


# --- Notities bij donateurs ---
@router.get("/admin/users/{user_id}/notes")
async def list_user_notes(user_id: str, admin: dict = Depends(get_admin_user)):
    await _require_subject("user", user_id)
    return await _list_notes("user", user_id)


@router.post("/admin/users/{user_id}/notes")
async def create_user_note(user_id: str, body: OrgNoteCreate, admin: dict = Depends(get_admin_user)):
    await _require_subject("user", user_id)
    return await _create_note("user", user_id, body, admin)


@router.patch("/admin/users/{user_id}/notes/{note_id}")
async def update_user_note(user_id: str, note_id: str, body: OrgNoteUpdate, admin: dict = Depends(get_admin_user)):
    return await _update_note("user", user_id, note_id, body)


@router.delete("/admin/users/{user_id}/notes/{note_id}")
async def delete_user_note(user_id: str, note_id: str, admin: dict = Depends(get_admin_user)):
    return await _delete_note("user", user_id, note_id)


# --- Tags op donateurs ---
# Losse koppeltabel 'crm_user_tags' ({userId, tagIds}) i.p.v. een veld op
# het users-document: auth/me geeft dat document terug aan de donateur
# zelf, en de CRM-tags zijn strikt admin-only.
@router.get("/admin/users/{user_id}/crm-tags")
async def list_user_tags(user_id: str, admin: dict = Depends(get_admin_user)):
    await _require_subject("user", user_id)
    doc = await db.crm_user_tags.find_one({"userId": user_id})
    return {"tags": (doc or {}).get("tagIds", [])}


@router.put("/admin/users/{user_id}/crm-tags")
async def set_user_tags(user_id: str, body: dict, admin: dict = Depends(get_admin_user)):
    await _require_subject("user", user_id)
    tag_ids = body.get("tags")
    if not isinstance(tag_ids, list) or any(not isinstance(t, str) for t in tag_ids):
        raise HTTPException(422, "tags moet een lijst van tag-ID's zijn")
    if tag_ids:
        known = {t["id"] async for t in db.org_tags.find({"id": {"$in": tag_ids}}, {"id": 1})}
        unknown = [t for t in tag_ids if t not in known]
        if unknown:
            raise HTTPException(422, f"Onbekende tag(s): {', '.join(unknown)}")
    await db.crm_user_tags.update_one(
        {"userId": user_id},
        {"$set": {"tagIds": tag_ids, "updatedAt": now_iso()}},
        upsert=True,
    )
    return {"tags": tag_ids}
