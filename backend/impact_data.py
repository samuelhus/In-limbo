from __future__ import annotations

from fastapi import HTTPException

import impact as impact_calc
from localized_urls import get_frontend_path


async def load_organisation_impact(db, org_id: str, year: int | None = None, lang: str = "nl"):
    org = await db.organisations.find_one({"$or": [{"id": org_id}, {"slug": org_id}]})
    if not org or org.get("status") not in ("active", "inactive"):
        raise HTTPException(404, "Organisatie niet gevonden")
    resolved_org_id = org["id"]

    date_filter = None
    if year is not None:
        date_filter = {"$gte": f"{year}-01-01", "$lt": f"{year + 1}-01-01"}

    transfer_query = {
        "$or": [
            {"senderOrganisationId": resolved_org_id},
            {"offererOrganisationId": resolved_org_id},
            {"receiverOrganisationId": resolved_org_id},
        ],
    }
    checkin_query = {"organisationId": resolved_org_id}
    checkout_query = {"organisationId": resolved_org_id}
    if date_filter:
        transfer_query["createdAt"] = date_filter
        checkin_query["createdAt"] = date_filter
        checkout_query["createdAt"] = date_filter

    transfers = await db.platform_transfers.find(
        transfer_query, {"_id": 0, "material": 1, "weightKg": 1},
    ).to_list(10_000)
    checkins = await db.checkins.find(checkin_query, {"_id": 0, "items": 1}).to_list(10_000)
    checkouts = await db.checkouts.find(checkout_query, {"_id": 0, "items": 1}).to_list(10_000)

    combined = impact_calc.combine(
        impact_calc.summarize_flat(transfers),
        impact_calc.summarize_nested(checkins),
        impact_calc.summarize_nested(checkouts),
    )
    return org, {**combined, "year": year, "methodology": get_frontend_path("impactMethodologie", lang)}
