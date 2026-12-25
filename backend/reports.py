"""Meldingen (admin-overzicht van platformgebeurtenissen), zie prd/PRD_meldingen_admin.md.

Los van notifications.py::create_notification — een Melding is gericht aan de
admin-groep als geheel (gedeelde open/afgehandeld-status), niet aan één
specifieke gebruiker (PRD §3). create_report is het enige insertpunt voor
db.reports, hergebruikt door alle 6 triggers (§5) zodat elke call site
dezelfde vorm/insert-logica deelt in plaats van los MongoDB-verkeer per
call site (PRD §8). Faalt zacht, net als create_notification — een Melding
mag nooit de onderliggende gebruikersflow (aanbieding melden, zoekertje
plaatsen, evaluatie stemmen, gesprek blokkeren, ...) laten mislukken.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from email_templates import build_dropoff_mailto

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def create_report(
    db,
    r_type: str,
    target_type: str,
    target_id: str,
    message: str,
    target_title: Optional[str] = None,
    meta: Optional[dict] = None,
) -> None:
    """Insert een nieuwe Melding. Zie ReportType/ReportTargetType in models.py
    voor de geldige waarden van r_type/target_type."""
    try:
        doc = {
            "id": str(uuid.uuid4()),
            "type": r_type,
            "status": "open",
            "createdAt": _now_iso(),
            "targetType": target_type,
            "targetId": target_id,
            "targetTitle": target_title,
            "message": message,
            "meta": meta or {},
            "handledByAdminId": None,
            "handledAt": None,
        }
        await db.reports.insert_one(doc)
    except Exception as e:
        logger.warning("Report insert failed (%s/%s): %s", r_type, target_id, e)


async def report_already_exists(
    db,
    r_type: str,
    target_id: str,
    *,
    only_open: bool = False,
    meta_filter: Optional[dict] = None,
) -> bool:
    """Idempotentiecheck: bestaat er al een Melding van dit type voor dit
    target? Gebruikt door de triggers die dat vereisen (PRD §6.1/§6.2) —
    de overige triggers hebben geen idempotentie-vraagstuk (zie PRD §6.3/6.4/6.6)
    of regelen dit anders (§6.5, via het adminReported-veld op game_evaluations)."""
    query: dict = {"type": r_type, "targetId": target_id}
    if only_open:
        query["status"] = "open"
    if meta_filter:
        for k, v in meta_filter.items():
            query[f"meta.{k}"] = v
    existing = await db.reports.find_one(query, {"_id": 0, "id": 1})
    return existing is not None


async def enrich_listing_report_contacts(db, items: list[dict]) -> None:
    dropoff_keys = {
        "deadline_approaching": "dropoff_deadline_approaching",
        "listing_expired_unrehomed": "dropoff_listing_expired_unrehomed",
    }
    report_types = set(dropoff_keys)
    reports = [
        item for item in items
        if item.get("targetType") == "listing" and item.get("type") in report_types
    ]
    if not reports:
        return

    listing_ids = list({report.get("targetId") for report in reports if report.get("targetId")})
    if not listing_ids:
        return

    listings = await db.listings.find(
        {"id": {"$in": listing_ids}},
        {"_id": 0, "id": 1, "userId": 1, "organisationId": 1, "title": 1, "deadline": 1},
    ).to_list(1000)
    listings_by_id = {listing["id"]: listing for listing in listings}

    user_ids = list({listing.get("userId") for listing in listings if listing.get("userId")})
    users = []
    if user_ids:
        users = await db.users.find(
            {"id": {"$in": user_ids}},
            {"_id": 0, "id": 1, "email": 1, "firstName": 1, "lastName": 1, "username": 1, "companyName": 1, "preferredLanguage": 1},
        ).to_list(1000)
    users_by_id = {user["id"]: user for user in users}

    org_ids = list({listing.get("organisationId") for listing in listings if listing.get("organisationId")})
    orgs = []
    if org_ids:
        orgs = await db.organisations.find(
            {"id": {"$in": org_ids}},
            {"_id": 0, "id": 1, "name": 1},
        ).to_list(1000)
    orgs_by_id = {org["id"]: org for org in orgs}

    for report in reports:
        listing = listings_by_id.get(report.get("targetId"))
        if not listing:
            continue
        owner = users_by_id.get(listing.get("userId")) or {}
        org = orgs_by_id.get(listing.get("organisationId")) or {}
        meta = dict(report.get("meta") or {})
        if owner.get("email"):
            meta["offererEmail"] = owner["email"]
        owner_name = " ".join(
            part for part in [owner.get("firstName"), owner.get("lastName")] if part
        ).strip()
        recipient_name = org.get("name") or owner.get("companyName") or owner_name or owner.get("username")
        if recipient_name:
            meta["organisationName"] = recipient_name
        if owner:
            meta["language"] = owner.get("preferredLanguage") or "nl"
        if listing.get("deadline"):
            meta["deadline"] = listing["deadline"]
        if listing.get("title"):
            report["targetTitle"] = listing["title"]
        report["meta"] = meta
        if report.get("type") in dropoff_keys:
            report["mailto"] = await build_dropoff_mailto(dropoff_keys[report["type"]], report, db)
