from __future__ import annotations
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from auth import get_admin_user
from deps import db, now_iso
from models import AdminAddressCreate, AdminAddressUpdate

router = APIRouter()


def _serialize_address(doc: dict) -> dict:
    result = {
        "id": doc["id"],
        "name": doc["name"],
        "address": doc["address"],
        "attention": doc.get("attention") or "",
        "abbreviation": doc.get("abbreviation") or "",
        "createdAt": doc["createdAt"],
    }
    if doc.get("updatedAt"):
        result["updatedAt"] = doc["updatedAt"]
    return result


def _address_filter(q: str | None) -> dict:
    if not q or not q.strip():
        return {}
    regex = {"$regex": re.escape(q.strip()), "$options": "i"}
    return {"$or": [{"name": regex}, {"address": regex}]}


@router.get("/admin/addresses")
async def list_admin_addresses(
    q: str | None = Query(None, max_length=200),
    admin: dict = Depends(get_admin_user),
):
    docs = await db.admin_addresses.find(_address_filter(q), {"_id": 0}).sort("name", 1).to_list(1000)
    return [_serialize_address(doc) for doc in docs]


@router.post("/admin/addresses")
async def create_admin_address(
    body: AdminAddressCreate,
    admin: dict = Depends(get_admin_user),
):
    doc = {
        "id": str(uuid.uuid4()),
        "name": body.name,
        "address": body.address,
        "attention": body.attention,
        "abbreviation": body.abbreviation,
        "createdAt": now_iso(),
    }
    await db.admin_addresses.insert_one(doc)
    return _serialize_address(doc)


@router.patch("/admin/addresses/{address_id}")
async def update_admin_address(
    address_id: str,
    body: AdminAddressUpdate,
    admin: dict = Depends(get_admin_user),
):
    existing = await db.admin_addresses.find_one({"id": address_id})
    if not existing:
        raise HTTPException(404, "Adres niet gevonden")
    update = body.model_dump(exclude_unset=True, exclude_none=True)
    if update:
        update["updatedAt"] = now_iso()
        await db.admin_addresses.update_one({"id": address_id}, {"$set": update})
    updated = await db.admin_addresses.find_one({"id": address_id})
    return _serialize_address(updated)


@router.delete("/admin/addresses/{address_id}")
async def delete_admin_address(
    address_id: str,
    admin: dict = Depends(get_admin_user),
):
    result = await db.admin_addresses.delete_one({"id": address_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Adres niet gevonden")
    return {"success": True}
