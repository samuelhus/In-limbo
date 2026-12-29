"""Admin routes: validatie-queue, beslissingen, gebruikers/orgs CRUD, onderhoud, statistieken."""
from __future__ import annotations
import calendar
import csv
import io
import re

from fastapi import APIRouter, HTTPException, Depends, Query, Body
from fastapi.responses import Response

from deps import db, now_iso, strip_mongo, anonymize_user, slugify, generate_unique_org_slug
from models import AdminDecision, AdminUserUpdate, AdminOrgUpdate, EmailTemplateUpdate
from auth import get_admin_user
from localized_urls import get_frontend_url
from notifications import maybe_send_email, render_email, pick_lang
from reports import enrich_listing_report_contacts
from tasks import archive_expired_listings, mark_inactive_orgs
from email_templates import build_email, list_templates, reset_template, save_template

router = APIRouter()


@router.get("/admin/validation-queue")
async def admin_queue(admin: dict = Depends(get_admin_user)):
    """Returns pending users + pending orgs + donateurs. Groups new-org registrations."""
    pending_users = []
    async for u in db.users.find({"status": "pending"}).sort("createdAt", -1):
        u = strip_mongo(u)
        org = await db.organisations.find_one({"id": u.get("organisationId")}) if u.get("organisationId") else None
        u["organisation"] = strip_mongo(org) if org else None
        previous = await db.users.count_documents({
            "email": u["email"], "status": "rejected", "id": {"$ne": u["id"]},
        })
        u["previousRejections"] = previous
        pending_users.append(u)

    pending_orgs = []
    async for o in db.organisations.find({"status": "pending"}).sort("createdAt", -1):
        pending_orgs.append(strip_mongo(o))

    donateurs = []
    async for u in db.users.find({"role": "donateur"}).sort("createdAt", -1):
        donateurs.append(strip_mongo(u))

    return {"pendingUsers": pending_users, "pendingOrgs": pending_orgs, "donateurs": donateurs}


@router.post("/admin/users/{user_id}/decision")
async def admin_decide_user(
    user_id: str, body: AdminDecision, admin: dict = Depends(get_admin_user),
):
    target = await db.users.find_one({"id": user_id})
    if not target:
        raise HTTPException(404, "Gebruiker niet gevonden")
    now = now_iso()

    if body.decision == "approve":
        await db.users.update_one(
            {"id": user_id},
            {"$set": {"status": "validated", "rejectionReason": None}},
        )
        org = await db.organisations.find_one({"id": target["organisationId"]})
        if org and org["status"] == "pending":
            await db.organisations.update_one(
                {"id": org["id"]},
                {"$set": {"status": "active", "updatedAt": now}},
            )
        first = target.get("firstName") or target.get("username") or ""
        lang = pick_lang(target)
        if lang == "fr":
            fallback = {
                "title": "Bienvenue chez In Limbo",
                "subject": "Bienvenue chez In Limbo — votre compte est activé",
                "body_lines": [
                    f"Bonjour {first},",
                    "Votre compte est activé. Vous avez maintenant accès au catalogue complet et pouvez faire des demandes ou proposer du matériel.",
                    "Merci de contribuer à un secteur culturel circulaire à Bruxelles.",
                ],
                "cta_text": "Accéder à la plateforme →",
                "cta_url": get_frontend_url("catalogus", lang),
            }
        else:
            fallback = {
                "title": "Welkom bij In Limbo",
                "subject": "Welkom bij In Limbo — je account is geactiveerd",
                "body_lines": [
                    f"Dag {first},",
                    "Je account is geactiveerd. Je hebt nu toegang tot de volledige catalogus en kan aanvragen indienen of materiaal aanbieden.",
                    "Bedankt om mee te bouwen aan een circulaire culturele sector in Brussel.",
                ],
                "cta_text": "Ga naar het platform →",
                "cta_url": get_frontend_url("catalogus", lang),
            }
        html, subject = await build_email(
            "account_validated", lang, {"first": first}, db, fallback,
        )
        await maybe_send_email(db, user_id, "account_validated", target.get("email"),
                               subject, html)
        return {"ok": True, "status": "validated"}

    # reject
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"status": "rejected", "rejectionReason": body.rejectionReason}},
    )
    org = await db.organisations.find_one({"id": target["organisationId"]})
    if org and org["status"] == "pending":
        other_members = await db.users.count_documents({
            "organisationId": org["id"], "id": {"$ne": user_id},
        })
        if other_members == 0:
            await db.organisations.update_one(
                {"id": org["id"]},
                {"$set": {"status": "rejected", "rejectionReason": body.rejectionReason, "updatedAt": now}},
            )
    return {"ok": True, "status": "rejected"}


@router.post("/admin/organisations/{org_id}/decision")
async def admin_decide_org(
    org_id: str, body: AdminDecision, admin: dict = Depends(get_admin_user),
):
    org = await db.organisations.find_one({"id": org_id})
    if not org:
        raise HTTPException(404, "Organisatie niet gevonden")
    if body.decision == "approve":
        await db.organisations.update_one(
            {"id": org_id}, {"$set": {"status": "active", "updatedAt": now_iso()}}
        )
        return {"ok": True}
    await db.organisations.update_one(
        {"id": org_id},
        {"$set": {"status": "rejected", "rejectionReason": body.rejectionReason, "updatedAt": now_iso()}},
    )
    return {"ok": True}


@router.get("/admin/users")
async def admin_list_users(
    q: str | None = Query(None),
    organisation_id: str | None = Query(None),
    status: str | None = Query(None),
    role: str | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_admin_user)
):
    filt: dict = {}
    if q and len(q) >= 2:
        regex = {"$regex": re.escape(q), "$options": "i"}
        filt["$or"] = [
            {"firstName": regex}, {"lastName": regex},
            {"username": regex}, {"email": regex},
        ]
    if organisation_id:
        filt["organisationId"] = organisation_id
    if status:
        filt["status"] = status
    if role:
        filt["role"] = role
    total = await db.users.count_documents(filt)
    users = await db.users.find(filt, {"_id": 0, "passwordHash": 0}).skip(skip).limit(limit).to_list(limit)
    org_ids = [u["organisationId"] for u in users if u.get("organisationId")]
    orgs: dict = {}
    if org_ids:
        async for o in db.organisations.find({"id": {"$in": org_ids}}, {"_id": 0, "id": 1, "name": 1, "slug": 1}):
            orgs[o["id"]] = o
    for u in users:
        org = orgs.get(u.get("organisationId")) or {}
        u["organisationName"] = org.get("name")
        u["organisationSlug"] = org.get("slug")
    return {"total": total, "items": users}


@router.get("/admin/donateurs/search")
async def search_donateur_companies(q: str = Query(..., min_length=2), admin: dict = Depends(get_admin_user)):
    """Zoekt bedrijfs-donateurs op bedrijfsnaam — gebruikt bij de magazijn-
    checkin, zodat een admin daar ook een donerend bedrijf kan opzoeken i.p.v.
    enkel organisaties (zelfde zoekervaring als /organisations/search)."""
    regex = {"$regex": re.escape(q), "$options": "i"}
    docs = await db.users.find(
        {"role": "donateur", "donorType": "bedrijf", "status": "validated", "companyName": regex},
        {"_id": 0, "id": 1, "companyName": 1},
    ).limit(10).to_list(10)
    return docs


@router.patch("/admin/users/{user_id}")
async def admin_update_user(user_id: str, body: AdminUserUpdate, admin: dict = Depends(get_admin_user)):
    existing = await db.users.find_one({"id": user_id})
    if not existing:
        raise HTTPException(404, "Gebruiker niet gevonden")
    update = {"updatedAt": now_iso()}
    if body.firstName is not None:
        update["firstName"] = body.firstName
    if body.lastName is not None:
        update["lastName"] = body.lastName
    if body.username:
        update["username"] = body.username
    if body.email is not None:
        clash = await db.users.find_one({"email": body.email.lower(), "id": {"$ne": user_id}})
        if clash:
            raise HTTPException(409, "E-mailadres al in gebruik")
        update["email"] = body.email.lower()
    if body.phone is not None:
        update["phone"] = body.phone
    if body.role is not None:
        update["role"] = body.role
    if body.status is not None:
        update["status"] = body.status
    if body.preferredLanguage is not None:
        update["preferredLanguage"] = body.preferredLanguage
    await db.users.update_one({"id": user_id}, {"$set": update})
    updated = await db.users.find_one({"id": user_id}, {"_id": 0, "passwordHash": 0})
    return strip_mongo(updated)


@router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, admin: dict = Depends(get_admin_user)):
    """GDPR-verwijdering van een gebruiker (donateur, user, admin).
    Anonimiseert persoonsgegevens (zie deps.anonymize_user) en archiveert
    zijn/haar aanbiedingen. Aanvragen blijven behouden (bevatten geen
    persoonsgegevens, enkel een verwijzing — de naam wordt automatisch
    anoniem via de anonimisatie van de gebruiker zelf)."""
    if user_id == admin["id"]:
        raise HTTPException(400, "Je kan jezelf niet verwijderen")
    existing = await db.users.find_one({"id": user_id})
    if not existing:
        raise HTTPException(404, "Gebruiker niet gevonden")
    await db.listings.update_many(
        {"userId": user_id},
        {"$set": {"status": "gearchiveerd", "updatedAt": now_iso()}},
    )
    await anonymize_user(db, user_id)
    return {"ok": True}


CATEGORY_LABELS = {
    "beeldende_kunsten": "Beeldende kunsten",
    "jeugdwerk": "Jeugdwerk",
    "podiumkunsten": "Podiumkunsten",
    "noodopvang": "Noodopvang",
    "sociaal_werk": "Sociaal werk",
    "sport": "Sport",
    "educatie": "Educatie",
    "ander": "Ander",
}


def _org_filter(q: str | None, category: str | None, status: str | None, tags: list[str] | None = None) -> dict:
    filt: dict = {}
    if q and len(q) >= 2:
        filt["name"] = {"$regex": re.escape(q), "$options": "i"}
    if category:
        filt["category"] = category
    if status:
        filt["status"] = status
    if tags:
        # Multi-select EN: organisatie moet álle gekozen tags hebben.
        filt["tags"] = {"$all": tags}
    return filt


def _org_sort(sort: str | None) -> tuple[str, int]:
    sort_field, sort_dir = "createdAt", -1
    if sort == "createdAt_asc":
        sort_field, sort_dir = "createdAt", 1
    elif sort == "name_asc":
        sort_field, sort_dir = "name", 1
    elif sort == "name_desc":
        sort_field, sort_dir = "name", -1
    return sort_field, sort_dir


@router.get("/admin/organisations")
async def admin_list_organisations(
    q: str | None = Query(None),
    category: str | None = Query(None),
    status: str | None = Query(None),
    tags: str | None = Query(None),
    sort: str | None = Query("createdAt_desc"),
    admin: dict = Depends(get_admin_user),
):
    tag_ids = [t for t in (tags or "").split(",") if t]
    filt = _org_filter(q, category, status, tag_ids)
    sort_field, sort_dir = _org_sort(sort)

    orgs = await db.organisations.find(filt, {"_id": 0}).sort(sort_field, sort_dir).to_list(500)

    org_ids = [o["id"] for o in orgs]
    users_by_org: dict = {}
    if org_ids:
        async for u in db.users.find(
            {"organisationId": {"$in": org_ids}},
            {"_id": 0, "organisationId": 1, "id": 1, "firstName": 1, "lastName": 1, "email": 1},
        ):
            name = " ".join(x for x in [u.get("firstName"), u.get("lastName")] if x).strip()
            users_by_org.setdefault(u.get("organisationId"), []).append({
                "id": u.get("id"),
                "name": name or (u.get("email") or "Onbekend"),
                "email": u.get("email") or "",
            })
    for org in orgs:
        org["users"] = users_by_org.get(org["id"], [])
        org["userCount"] = len(org["users"])
        # Expose inactiveSince from updatedAt when org is inactive
        if org.get("status") == "inactive" and org.get("updatedAt"):
            org["inactiveSince"] = org["updatedAt"]
    return orgs


@router.get("/admin/organisations/export")
async def admin_export_organisations(
    q: str | None = Query(None),
    category: str | None = Query(None),
    status: str | None = Query(None),
    tags: str | None = Query(None),
    sort: str | None = Query("createdAt_desc"),
    admin: dict = Depends(get_admin_user),
):
    """CSV-export van de organisaties binnen dezelfde filters als de lijst
    (tags inbegrepen, zelfde EN-gedrag).

    Excel-vriendelijk: UTF-8 met BOM en puntkomma als scheidingsteken.
    E-mail en telefoon komen van het eerste bijhorende gebruikersaccount.
    """
    tag_ids = [t for t in (tags or "").split(",") if t]
    sort_field, sort_dir = _org_sort(sort)
    orgs = await db.organisations.find(_org_filter(q, category, status, tag_ids), {"_id": 0}).sort(sort_field, sort_dir).to_list(500)

    org_ids = [o["id"] for o in orgs]
    contacts: dict = {}
    if org_ids:
        async for u in db.users.find(
            {"organisationId": {"$in": org_ids}},
            {"_id": 0, "organisationId": 1, "email": 1, "phone": 1},
        ):
            oid = u.get("organisationId")
            if oid and oid not in contacts:
                contacts[oid] = {"email": u.get("email") or "", "phone": u.get("phone") or ""}
    tag_names = {t["id"]: t["name"] async for t in db.org_tags.find({}, {"_id": 0, "id": 1, "name": 1})}

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writerow([
        "Naam", "Status", "Categorieën", "Tags", "Beschrijving", "Adres", "Website",
        "E-mail", "Telefoon", "Profiel-URL", "Aangemaakt op",
    ])
    for o in orgs:
        cats = o.get("categories") or ([o["category"]] if o.get("category") else [])
        c = contacts.get(o["id"], {})
        writer.writerow([
            o.get("name") or "",
            o.get("status") or "",
            ", ".join(CATEGORY_LABELS.get(cat, cat) for cat in cats),
            ", ".join(tag_names[t] for t in o.get("tags", []) if t in tag_names),
            o.get("description") or "",
            o.get("address") or "",
            o.get("website") or "",
            c.get("email", ""),
            c.get("phone", ""),
            get_frontend_url("organisationDetail", "nl", id=o.get("slug") or o.get("id")),
            (o.get("createdAt") or "")[:10],
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="organisaties-export.csv"'},
    )


@router.patch("/admin/organisations/{org_id}")
async def admin_update_organisation(org_id: str, body: AdminOrgUpdate, admin: dict = Depends(get_admin_user)):
    existing = await db.organisations.find_one({"id": org_id})
    if not existing:
        raise HTTPException(404, "Organisatie niet gevonden")
    update = {"updatedAt": now_iso()}
    if body.name is not None:
        update["name"] = body.name
    if body.description is not None:
        update["description"] = body.description
    if body.descriptionFr is not None:
        update["descriptionFr"] = body.descriptionFr
    if body.category is not None:
        update["category"] = body.category
    if body.categories is not None:
        if not body.categories:
            raise HTTPException(422, "Kies minstens één categorie")
        update["categories"] = body.categories
        update["category"] = body.categories[0]
    if body.address is not None:
        update["address"] = body.address
    if body.website is not None:
        update["website"] = body.website
    if body.status is not None:
        update["status"] = body.status
    if body.photos is not None:
        update["photos"] = body.photos
    if body.photoCaptions is not None:
        update["photoCaptions"] = body.photoCaptions
    if body.tags is not None:
        # Alleen bestaande tag-ID's accepteren (geen stille garbage in de lijst);
        # een lege lijst is toegestaan om alle tags van de organisatie te wissen.
        if body.tags:
            known = {t["id"] async for t in db.org_tags.find({"id": {"$in": body.tags}}, {"id": 1})}
            unknown = [t for t in body.tags if t not in known]
            if unknown:
                raise HTTPException(422, f"Onbekende tag(s): {', '.join(unknown)}")
        update["tags"] = body.tags
    if body.studentCheckout is not None:
        update["studentCheckout"] = body.studentCheckout
    if body.slug is not None:
        desired = slugify(body.slug) if body.slug.strip() else await generate_unique_org_slug(db, existing["name"], org_id)
        if desired != existing.get("slug"):
            desired = await generate_unique_org_slug(db, desired, org_id)
        update["slug"] = desired
    await db.organisations.update_one({"id": org_id}, {"$set": update})
    updated = await db.organisations.find_one({"id": org_id}, {"_id": 0})
    return strip_mongo(updated)


@router.get("/admin/organisations/{org_id}/stats")
async def admin_org_stats(org_id: str, admin: dict = Depends(get_admin_user)):
    """Statistieken per organisatie: totalen + evolutie per jaar."""
    org = await db.organisations.find_one({"id": org_id}, {"_id": 0})
    if not org:
        raise HTTPException(404, "Organisatie niet gevonden")

    # Haal alle user IDs op voor deze org
    user_docs = await db.users.find({"organisationId": org_id}, {"id": 1, "_id": 0}).to_list(1000)
    user_ids = [u["id"] for u in user_docs]
    member_count = len(user_ids)

    # Helper: evolutie per jaar voor een aggregatie
    async def _per_year(coll, match_filt, sum_field):
        pipeline = [
            {"$match": match_filt},
            {"$addFields": {"year": {"$substr": ["$createdAt", 0, 4]}}},
            {"$group": {"_id": "$year", "total": {"$sum": f"${sum_field}"}, "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        result = {}
        async for doc in coll.aggregate(pipeline):
            result[doc["_id"]] = {"kg": round(doc["total"], 2), "count": doc["count"]}
        return result

    # 1. Ontvangen via platform (platform_transfers waar receiver = deze org)
    platform_recv_filt = {"receiverOrganisationId": org_id}
    platform_recv_total_doc = await db.platform_transfers.aggregate([
        {"$match": platform_recv_filt},
        {"$group": {"_id": None, "kg": {"$sum": "$weightKg"}, "count": {"$sum": 1}}},
    ]).to_list(1)
    platform_recv_total = platform_recv_total_doc[0] if platform_recv_total_doc else {"kg": 0, "count": 0}
    platform_recv_per_year = await _per_year(db.platform_transfers, platform_recv_filt, "weightKg")

    # 2. Gegeven via platform (platform_transfers waar sender = deze org)
    platform_given_filt = {"$or": [{"senderOrganisationId": org_id}, {"offererOrganisationId": org_id}]}
    platform_given_total_doc = await db.platform_transfers.aggregate([
        {"$match": platform_given_filt},
        {"$group": {"_id": None, "kg": {"$sum": "$weightKg"}, "count": {"$sum": 1}}},
    ]).to_list(1)
    platform_given_total = platform_given_total_doc[0] if platform_given_total_doc else {"kg": 0, "count": 0}
    platform_given_per_year = await _per_year(db.platform_transfers, platform_given_filt, "weightKg")

    # 3. Gedoneerd aan magazijn via check-in (org doet check-in)
    checkin_filt = {"organisationId": org_id}
    checkin_total_doc = await db.checkins.aggregate([
        {"$match": checkin_filt},
        {"$group": {"_id": None, "kg": {"$sum": "$totalWeightKg"}, "count": {"$sum": 1}}},
    ]).to_list(1)
    checkin_total = checkin_total_doc[0] if checkin_total_doc else {"kg": 0, "count": 0}
    checkin_per_year = await _per_year(db.checkins, checkin_filt, "totalWeightKg")

    # 4. Ontvangen via magazijn check-out
    checkout_filt = {"organisationId": org_id}
    checkout_total_doc = await db.checkouts.aggregate([
        {"$match": checkout_filt},
        {"$group": {"_id": None, "kg": {"$sum": "$totalWeightKg"}, "count": {"$sum": 1}}},
    ]).to_list(1)
    checkout_total = checkout_total_doc[0] if checkout_total_doc else {"kg": 0, "count": 0}
    checkout_per_year = await _per_year(db.checkouts, checkout_filt, "totalWeightKg")

    # 5. Aanbiedingen (listings) van leden van deze org
    listings_filt = {"userId": {"$in": user_ids}} if user_ids else {"userId": "__none__"}
    listings_active = await db.listings.count_documents({**listings_filt, "status": {"$in": ["beschikbaar", "in_magazijn"]}})
    listings_archived = await db.listings.count_documents({**listings_filt, "status": "gearchiveerd"})
    listings_herbestemd = await db.listings.count_documents({**listings_filt, "status": "herbestemd"})

    # Evolutie listings per jaar (op basis van createdAt)
    listings_per_year_raw = {}
    if user_ids:
        async for doc in db.listings.aggregate([
            {"$match": listings_filt},
            {"$addFields": {"year": {"$substr": ["$createdAt", 0, 4]}}},
            {"$group": {"_id": "$year", "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]):
            listings_per_year_raw[doc["_id"]] = doc["count"]

    return {
        "org": {"id": org["id"], "name": org["name"], "category": org.get("category"), "status": org.get("status")},
        "members": member_count,
        "platform_received": {
            "total_kg": round(platform_recv_total.get("kg", 0), 2),
            "total_count": platform_recv_total.get("count", 0),
            "per_year": platform_recv_per_year,
        },
        "platform_given": {
            "total_kg": round(platform_given_total.get("kg", 0), 2),
            "total_count": platform_given_total.get("count", 0),
            "per_year": platform_given_per_year,
        },
        "checkins": {
            "total_kg": round(checkin_total.get("kg", 0), 2),
            "total_count": checkin_total.get("count", 0),
            "per_year": checkin_per_year,
        },
        "checkouts": {
            "total_kg": round(checkout_total.get("kg", 0), 2),
            "total_count": checkout_total.get("count", 0),
            "per_year": checkout_per_year,
        },
        "listings": {
            "active": listings_active,
            "archived": listings_archived,
            "herbestemd": listings_herbestemd,
            "per_year": listings_per_year_raw,
        },
    }


@router.delete("/admin/organisations/{org_id}")
async def admin_delete_organisation(org_id: str, admin: dict = Depends(get_admin_user)):
    """Verwijdert een organisatie én anonimiseert (GDPR) alle leden ervan.
    De organisatie zelf wordt volledig verwijderd (geen persoonsgegevens,
    enkel entiteitsdata) — de leden worden geanonimiseerd, niet hard verwijderd."""
    existing = await db.organisations.find_one({"id": org_id})
    if not existing:
        raise HTTPException(404, "Organisatie niet gevonden")
    users = await db.users.find({"organisationId": org_id}, {"id": 1}).to_list(1000)
    user_ids = [u["id"] for u in users]
    if user_ids:
        await db.listings.update_many(
            {"userId": {"$in": user_ids}},
            {"$set": {"status": "gearchiveerd", "updatedAt": now_iso()}},
        )
        for uid in user_ids:
            await anonymize_user(db, uid)
    await db.organisations.delete_one({"id": org_id})
    return {"ok": True, "deletedUsers": len(user_ids)}


@router.post("/admin/maintenance/run")
async def admin_run_maintenance(admin: dict = Depends(get_admin_user)):
    archived = await archive_expired_listings(db)
    inactive = await mark_inactive_orgs(db)
    return {"archived": archived, "inactiveOrgs": inactive}


# --------------------------------------------------------------------------
# ADMIN STATS
# --------------------------------------------------------------------------
@router.get("/admin/stats/available-periods")
async def get_available_periods(admin: dict = Depends(get_admin_user)):
    pipeline = [
        {"$group": {"_id": {"$substr": ["$createdAt", 0, 4]}}},
        {"$project": {"year": "$_id", "_id": 0}},
    ]
    years: set[str] = set()
    for coll in [db.checkouts, db.platform_transfers, db.checkins]:
        async for doc in coll.aggregate(pipeline):
            if doc.get("year"):
                years.add(doc["year"])
    return {"years": sorted(years, reverse=True)}


@router.get("/admin/stats")
async def get_stats(
    year: int | None = Query(None),
    month: int | None = Query(None),
    admin: dict = Depends(get_admin_user),
):
    date_filter: dict = {}
    if year and month:
        last_day = calendar.monthrange(year, month)[1]
        start = f"{year}-{month:02d}-01"
        end = f"{year}-{month:02d}-{last_day:02d}T23:59:59"
        date_filter = {"createdAt": {"$gte": start, "$lte": end}}
    elif year:
        date_filter = {"createdAt": {"$gte": f"{year}-01-01", "$lte": f"{year}-12-31T23:59:59"}}

    match_stage = ({"$match": date_filter},) if date_filter else ()

    # --- Totals via aggregation (geen documenten in RAM) ---
    async def _sum(coll, field: str) -> float:
        pipeline = [*match_stage, {"$group": {"_id": None, "total": {"$sum": f"${field}"}, "count": {"$sum": 1}}}]
        result = await coll.aggregate(pipeline).to_list(1)
        return (round(result[0]["total"], 2), result[0]["count"]) if result else (0.0, 0)

    total_magazijn_kg, checkouts_count = await _sum(db.checkouts, "totalWeightKg")
    total_platform_kg, transfers_count = await _sum(db.platform_transfers, "weightKg")
    total_checkin_kg, checkins_count = await _sum(db.checkins, "totalWeightKg")

    # --- Materiaal per checkout-item (unwind items array) ---
    material_checkout_pipeline = [
        *match_stage,
        {"$unwind": "$items"},
        {"$group": {"_id": "$items.material", "kg": {"$sum": "$items.weightKg"}}},
    ]
    material_stats: dict = {}
    async for doc in db.checkouts.aggregate(material_checkout_pipeline):
        material_stats.setdefault(doc["_id"], {"magazijn": 0, "platform": 0})
        material_stats[doc["_id"]]["magazijn"] = round(doc["kg"], 3)

    material_transfer_pipeline = [
        *match_stage,
        {"$group": {"_id": "$material", "kg": {"$sum": "$weightKg"}}},
    ]
    async for doc in db.platform_transfers.aggregate(material_transfer_pipeline):
        material_stats.setdefault(doc["_id"], {"magazijn": 0, "platform": 0})
        material_stats[doc["_id"]]["platform"] = round(doc["kg"], 3)

    # --- Per organisatie: magazijn ---
    org_magazijn_pipeline = [
        *match_stage,
        {"$group": {"_id": "$organisationId", "name": {"$first": "$organisationName"}, "kg": {"$sum": "$totalWeightKg"}}},
        {"$sort": {"kg": -1}},
    ]
    org_magazijn = [
        {"name": d["name"], "kg": round(d["kg"], 2)}
        async for d in db.checkouts.aggregate(org_magazijn_pipeline)
    ]

    # --- Per organisatie: platform ontvangen ---
    org_platform_pipeline = [
        *match_stage,
        {"$match": {"receiverOrganisationId": {"$exists": True, "$ne": None}}},
        {"$group": {"_id": "$receiverOrganisationId", "name": {"$first": "$receiverOrganisationName"}, "kg": {"$sum": "$weightKg"}}},
        {"$sort": {"kg": -1}},
    ]
    org_platform = [
        {"name": d.get("name") or "", "kg": round(d["kg"], 2)}
        async for d in db.platform_transfers.aggregate(org_platform_pipeline)
    ]

    # --- Per organisatie: platform gegeven ---
    org_givers_pipeline = [
        *match_stage,
        {"$addFields": {"_senderId": {"$ifNull": ["$senderOrganisationId", "$offererOrganisationId"]}}},
        {"$match": {"_senderId": {"$exists": True, "$ne": None}}},
        {"$group": {
            "_id": "$_senderId",
            "name": {"$first": {"$ifNull": ["$senderOrganisationName", None]}},
            "kg": {"$sum": "$weightKg"},
        }},
        {"$sort": {"kg": -1}},
    ]
    org_platform_givers_raw = await db.platform_transfers.aggregate(org_givers_pipeline).to_list(500)

    # Vul ontbrekende namen op via een batch lookup
    missing_ids = [d["_id"] for d in org_platform_givers_raw if not d.get("name")]
    name_map: dict = {}
    if missing_ids:
        async for org_doc in db.organisations.find({"id": {"$in": missing_ids}}, {"_id": 0, "id": 1, "name": 1}):
            name_map[org_doc["id"]] = org_doc["name"]

    org_platform_givers = [
        {"name": d.get("name") or name_map.get(d["_id"], ""), "kg": round(d["kg"], 2)}
        for d in org_platform_givers_raw
    ]

    # --- Per organisatie: checkins ---
    org_checkin_pipeline = [
        *match_stage,
        {"$match": {"organisationId": {"$exists": True, "$ne": None}}},
        {"$group": {"_id": "$organisationId", "name": {"$first": "$organisationName"}, "kg": {"$sum": "$totalWeightKg"}}},
        {"$sort": {"kg": -1}},
    ]
    org_checkin = [
        {"name": d.get("name") or "", "kg": round(d["kg"], 2)}
        async for d in db.checkins.aggregate(org_checkin_pipeline)
    ]

    # --- Per bedrijfs-donateur: checkins ---
    donateur_checkin_pipeline = [
        *match_stage,
        {"$match": {"donateurUserId": {"$exists": True, "$ne": None}}},
        {"$group": {"_id": "$donateurUserId", "name": {"$first": "$donateurCompanyName"}, "kg": {"$sum": "$totalWeightKg"}}},
        {"$sort": {"kg": -1}},
    ]
    donateur_checkin = [
        {"name": d.get("name") or "", "kg": round(d["kg"], 2)}
        async for d in db.checkins.aggregate(donateur_checkin_pipeline)
    ]

    return {
        "totals": {
            "magazijn_kg": total_magazijn_kg,
            "platform_kg": total_platform_kg,
            "checkin_kg": total_checkin_kg,
            "combined_kg": round(total_magazijn_kg + total_platform_kg, 2),
        },
        "by_material": material_stats,
        "by_org_magazijn": org_magazijn,
        "by_org_platform": org_platform,
        "by_org_platform_givers": org_platform_givers,
        "by_org_checkin": org_checkin,
        "by_donateur_checkin": donateur_checkin,
        "checkouts_count": checkouts_count,
        "transfers_count": transfers_count,
        "checkins_count": checkins_count,
    }


# ---------------------------------------------------------------------------
# Transacties: overzicht + ongedaan maken (checkin/checkout)
# ---------------------------------------------------------------------------
MAGAZIJN_LABEL = "Magazijn (In Limbo)"


def _items_material_summary(items: list[dict]) -> str:
    materials = [i.get("material") for i in (items or []) if i.get("material")]
    unique = list(dict.fromkeys(materials))
    if not unique:
        return ""
    if len(unique) == 1:
        return unique[0]
    return f"{unique[0]} +{len(unique) - 1}"


@router.get("/admin/transactions")
async def admin_list_transactions(
    admin: dict = Depends(get_admin_user),
    type: str | None = Query(None, description="platform | checkin | checkout"),
    organisationId: str | None = Query(None),
    receiverSearch: str | None = Query(None, description="Zoekterm op naam van de ontvangende organisatie (case-insensitive, deel van naam volstaat)"),
    dateFrom: str | None = Query(None, description="ISO datum, bv. 2026-01-01"),
    dateTo: str | None = Query(None, description="ISO datum, bv. 2026-12-31"),
    photoReceived: str | None = Query(None, description="'yes' of 'no' — filtert enkel platform/checkout (checkins hebben geen foto nodig)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """Eén samengevoegde, gepagineerde lijst van alle platform-overdrachten,
    checkins en checkouts — met van/naar-organisatie, materiaal en gewicht.
    De 3 bronnen hebben elk een ander schema en worden hier genormaliseerd
    naar één gemeenschappelijke vorm. Filtering/sortering gebeurt in-memory
    na ophalen (voldoende voor het verwachte datavolume van dit platform)."""
    date_filt: dict = {}
    if dateFrom:
        date_filt["$gte"] = dateFrom
    if dateTo:
        date_filt["$lte"] = dateTo + "T23:59:59"
    base_query: dict = {"createdAt": date_filt} if date_filt else {}

    rows: list[dict] = []

    if type in (None, "platform"):
        async for tr in db.platform_transfers.find(base_query).sort("createdAt", -1).limit(5000):
            from_id = tr.get("senderOrganisationId") or tr.get("offererOrganisationId")
            to_id = tr.get("receiverOrganisationId")
            if organisationId and organisationId not in (from_id, to_id):
                continue
            rows.append({
                "id": tr["id"],
                "type": "platform",
                "createdAt": tr.get("createdAt"),
                "fromOrgId": from_id,
                "fromOrgName": tr.get("senderOrganisationName"),
                "toOrgId": to_id,
                "toOrgName": tr.get("receiverOrganisationName"),
                "material": tr.get("material"),
                "weightKg": tr.get("weightKg"),
                "listingId": tr.get("listingId"),
                "listingTitle": tr.get("listingTitle"),
                "canDelete": False,  # aanbieding-overdrachten draai je terug via 'Herbestemming ongedaan maken' op de aanbieding zelf
                "needsPhoto": True,
                "photoReceived": bool(tr.get("photoReceived", False)),
            })

    if type in (None, "checkin"):
        async for c in db.checkins.find(base_query).sort("createdAt", -1).limit(5000):
            if organisationId and organisationId != c.get("organisationId"):
                continue
            rows.append({
                "id": c["id"],
                "type": "checkin",
                "createdAt": c.get("createdAt"),
                # checkin komt ofwel van een organisatie, ofwel van een
                # bedrijfs-donateur (zie CheckinCreate) — nooit beide.
                "fromOrgId": c.get("organisationId"),
                "fromOrgName": c.get("organisationName") or c.get("donateurCompanyName"),
                "toOrgId": None,
                "toOrgName": MAGAZIJN_LABEL,
                "material": _items_material_summary(c.get("items")),
                "weightKg": c.get("totalWeightKg"),
                "canDelete": True,
                "needsPhoto": False,
            })

    if type in (None, "checkout"):
        async for c in db.checkouts.find(base_query).sort("createdAt", -1).limit(5000):
            if organisationId and organisationId != c.get("organisationId"):
                continue
            rows.append({
                "id": c["id"],
                "type": "checkout",
                "createdAt": c.get("createdAt"),
                "fromOrgId": None,
                "fromOrgName": MAGAZIJN_LABEL,
                "toOrgId": c.get("organisationId"),
                "toOrgName": c.get("organisationName"),
                "material": _items_material_summary(c.get("items")),
                "weightKg": c.get("totalWeightKg"),
                "canDelete": True,
                "needsPhoto": True,
                "photoReceived": bool(c.get("photoReceived", False)),
                # Enkel gezet bij organisaties met studentCheckout aan (zie
                # routes/checkout.py) — geeft de admin zicht op wie de
                # checkout precies deed.
                "checkoutBy": c.get("checkoutBy"),
                "studentEmail": c.get("studentEmail"),
            })

    rows.sort(key=lambda r: r.get("createdAt") or "", reverse=True)

    if receiverSearch:
        needle = receiverSearch.strip().lower()
        rows = [r for r in rows if needle in (r.get("toOrgName") or "").lower()]

    if photoReceived == "yes":
        rows = [r for r in rows if r.get("needsPhoto") and r.get("photoReceived")]
    elif photoReceived == "no":
        rows = [r for r in rows if r.get("needsPhoto") and not r.get("photoReceived")]

    total = len(rows)
    page = rows[skip: skip + limit]
    return {"total": total, "items": page, "skip": skip, "limit": limit}


@router.delete("/admin/transactions/checkin/{checkin_id}")
async def admin_delete_checkin(checkin_id: str, admin: dict = Depends(get_admin_user)):
    result = await db.checkins.delete_one({"id": checkin_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Checkin niet gevonden")
    return {"ok": True}


@router.delete("/admin/transactions/checkout/{checkout_id}")
async def admin_delete_checkout(checkout_id: str, admin: dict = Depends(get_admin_user)):
    result = await db.checkouts.delete_one({"id": checkout_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Checkout niet gevonden")
    return {"ok": True}


@router.patch("/admin/transactions/{tx_type}/{tx_id}/photo-received")
async def admin_set_transaction_photo_received(
    tx_type: str,
    tx_id: str,
    body: dict = Body(...),
    admin: dict = Depends(get_admin_user),
):
    """Zet de 'foto ontvangen'-vlag op een aanbieding-overdracht of checkout.
    Checkins hebben hier bewust geen foto voor nodig (materiaal komt binnen,
    er is geen ontvanger om een foto van het resultaat te vragen)."""
    collection = {"platform": db.platform_transfers, "checkout": db.checkouts}.get(tx_type)
    if collection is None:
        raise HTTPException(400, "Ongeldig type — enkel 'platform' of 'checkout'")
    received = bool(body.get("received"))
    result = await collection.update_one({"id": tx_id}, {"$set": {"photoReceived": received}})
    if result.matched_count == 0:
        raise HTTPException(404, "Transactie niet gevonden")
    return {"ok": True, "photoReceived": received}


@router.get("/admin/email-templates")
async def admin_email_templates(admin: dict = Depends(get_admin_user)):
    return await list_templates(db)


@router.put("/admin/email-templates/{key}/{lang}")
async def admin_update_email_template(
    key: str,
    lang: str,
    body: EmailTemplateUpdate,
    admin: dict = Depends(get_admin_user),
):
    try:
        return await save_template(db, key, lang, body.model_dump(), admin["id"])
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.delete("/admin/email-templates/{key}/{lang}")
async def admin_reset_email_template(
    key: str,
    lang: str,
    admin: dict = Depends(get_admin_user),
):
    try:
        await reset_template(db, key, lang)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"ok": True}


# --------------------------------------------------------------------------
# Meldingen (zie prd/PRD_meldingen_admin.md) — team-overzicht van platform-
# gebeurtenissen, los van de per-gebruiker notificaties hierboven. Records
# worden aangemaakt via reports.py::create_report, aangeroepen vanuit de 6
# triggers verspreid over listings.py/search_requests.py/game.py/
# conversations.py/tasks.py (PRD §6) — hier enkel het admin-overzicht + de
# afhandel-acties (§4/§8).
# --------------------------------------------------------------------------
@router.get("/admin/reports")
async def list_reports(
    type_: str | None = Query(None, alias="type"),
    status: str | None = Query(None),
    admin: dict = Depends(get_admin_user),
):
    filt: dict = {}
    if type_:
        filt["type"] = type_
    if status and status != "alle":
        filt["status"] = status
    items = [strip_mongo(r) async for r in db.reports.find(filt).sort("createdAt", -1).limit(300)]
    await enrich_listing_report_contacts(db, items)
    return items


@router.get("/admin/reports/open-count")
async def reports_open_count(admin: dict = Depends(get_admin_user)):
    """Lichtgewicht aantal voor de badge in de admin-navigatie (§4), bedoeld
    om elke 60 sec gepolld te worden — zelfde patroon als de bestaande
    bell-badge (NotificationCenter.jsx)."""
    count = await db.reports.count_documents({"status": "open"})
    return {"count": count}


@router.patch("/admin/reports/{report_id}/handle")
async def handle_report(report_id: str, admin: dict = Depends(get_admin_user)):
    result = await db.reports.update_one(
        {"id": report_id},
        {"$set": {"status": "afgehandeld", "handledByAdminId": admin["id"], "handledAt": now_iso()}},
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Melding niet gevonden")
    updated = await db.reports.find_one({"id": report_id})
    return strip_mongo(updated)


@router.patch("/admin/reports/{report_id}/reopen")
async def reopen_report(report_id: str, admin: dict = Depends(get_admin_user)):
    """Voor per ongeluk afgevinkte meldingen (§4) — geen aparte geschiedenis
    van wie eerder afhandelde, die wordt gewoon overschreven bij de volgende
    'Afhandelen'."""
    result = await db.reports.update_one(
        {"id": report_id},
        {"$set": {"status": "open", "handledByAdminId": None, "handledAt": None}},
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Melding niet gevonden")
    updated = await db.reports.find_one({"id": report_id})
    return strip_mongo(updated)
