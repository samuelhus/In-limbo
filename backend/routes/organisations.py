"""Organisations: public list/search/get + member/admin update + jaarverslag PDF."""
from __future__ import annotations
import io
import re
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher

from fastapi import APIRouter, HTTPException, Depends, Query, Request
from fastapi.responses import StreamingResponse

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfgen import canvas as rl_canvas

from deps import db, now_iso, strip_mongo, limiter
from models import OrgUpdate
from auth import get_validated_user, get_admin_user
from notifications import FRONTEND_URL
import impact as impact_calc
from certificates import load_report_data, summarize_report_data, create_certificate, draw_certificate_page

router = APIRouter()


TRANSLATIONS = {
    "nl": {
        "title": "Jaarverslag",
        "year": "Jaar",
        "org": "Organisatie",
        "period": "Periode",
        "summary": "Overzicht",
        "platform_given": "Herbestemd via platform",
        "platform_received": "Ontvangen via platform",
        "magazijn_donated": "Gedoneerd aan magazijn",
        "magazijn_received": "Ontvangen uit magazijn",
        "checkin_detail": "Detail checkin sessies",
        "platform_given_detail": "Detail herbestemmingen via platform",
        "platform_received_detail": "Detail ontvangsten via platform",
        "listing_title": "Aanbieding",
        "date": "Datum",
        "material": "Materiaal",
        "weight": "Gewicht (kg)",
        "description": "Beschrijving",
        "total": "Totaal",
        "items": "items",
        "generated": "Gegenereerd op",
        "no_description": "—",
        "page": "Pagina",
        "co2_saved": "CO2-equivalent bespaard",
        "co2_methodology_link": "Hoe berekenen we dit?",
        "certificate_title": "CO₂-certificaat",
        "certificate_issued": "Uitgegeven op",
        "certificate_partial": "Tussentijds — gegevens tot en met",
        "certificate_total_weight": "Totaal materiaal",
        "certificate_co2": "CO₂-eq (kg)",
        "certificate_qr": "Scan om de echtheid te verifiëren",
        "certificate_id": "Certificaat-ID",
    },
    "fr": {
        "title": "Rapport annuel",
        "year": "Année",
        "org": "Organisation",
        "period": "Période",
        "summary": "Aperçu",
        "platform_given": "Redistribué via la plateforme",
        "platform_received": "Reçu via la plateforme",
        "magazijn_donated": "Donné au magasin",
        "magazijn_received": "Reçu du magasin",
        "checkin_detail": "Détail des sessions d'entrée",
        "platform_given_detail": "Détail des redistributions via la plateforme",
        "platform_received_detail": "Détail des réceptions via la plateforme",
        "listing_title": "Offre",
        "date": "Date",
        "material": "Matériau",
        "weight": "Poids (kg)",
        "description": "Description",
        "total": "Total",
        "items": "articles",
        "generated": "Généré le",
        "no_description": "—",
        "page": "Page",
        "co2_saved": "CO2-équivalent économisé",
        "co2_methodology_link": "Comment calculons-nous cela ?",
        "certificate_title": "Certificat CO₂",
        "certificate_issued": "Émis le",
        "certificate_partial": "Provisoire — données jusqu’au",
        "certificate_total_weight": "Matériau total",
        "certificate_co2": "CO₂-eq (kg)",
        "certificate_qr": "Scannez pour vérifier l’authenticité",
        "certificate_id": "ID du certificat",
    },
}

MINT = HexColor("#34D399")
BLACK = HexColor("#000000")
LIGHT = HexColor("#F4F4F5")
MUTED = HexColor("#6B7280")


def _strip_admin_fields(org: dict) -> dict:
    """Verwijdert admin-only CRM-velden (tags) vóór publieke returnedocumenten —
    zie routes/org_notes.py. Niet-admins (publiek én de organisatie zelf via
    /organisations/{id}) mogen die nooit zien."""
    org.pop("tags", None)
    return org


@router.get("/organisations")
@limiter.limit("20/minute")
async def list_organisations(
    request: Request,
    q: str = Query("", description="Search query for org name"),
    validated_only: bool = Query(True),
):
    """Public list. If validated_only, only orgs that passed validation —
    this includes 'inactive' (dormant >24mo, see tasks.mark_inactive_orgs):
    an org doesn't stop being a validated partner just because it's been
    quiet, so the partner page still lists it. Rate-limited — this is the
    /partners directory endpoint, a target for bulk scraping."""
    filt: dict = {}
    if validated_only:
        filt["status"] = {"$in": ["active", "inactive"]}
        # Hide orgs that explicitly opted out; treat missing field as visible (backwards-compat).
        filt["visibleOnPartnerPage"] = {"$ne": False}
    if q:
        if len(q) < 2:
            return []
        filt["name"] = {"$regex": q, "$options": "i"}

    cursor = db.organisations.find(filt).sort("name", 1).limit(50)
    out = []
    async for o in cursor:
        out.append(_strip_admin_fields(strip_mongo(o)))
    return out


def _normalize_org_name(name: str) -> str:
    """Lowercase, strip accents/punctuation and common legal-form words, collapse whitespace."""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    name = name.lower()
    name = re.sub(r"\b(vzw|asbl|bv|nv|de|het|la|le|les)\b", " ", name)
    name = re.sub(r"[^a-z0-9 ]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


@router.get("/organisations/check-similar")
async def check_similar_organisations(name: str = Query(..., min_length=2)):
    """Fuzzy-check of er al een (gelijkaardig genaamde) organisatie bestaat.
    Gebruikt bij registratie om te voorkomen dat dezelfde organisatie per ongeluk
    twee keer wordt geregistreerd onder een licht andere naam/schrijfwijze."""
    target = _normalize_org_name(name)
    if not target:
        return {"matches": []}

    docs = await db.organisations.find(
        {}, {"_id": 0, "id": 1, "name": 1, "status": 1},
    ).to_list(2000)

    matches = []
    for doc in docs:
        candidate = _normalize_org_name(doc.get("name", ""))
        if not candidate:
            continue
        ratio = SequenceMatcher(None, target, candidate).ratio()
        # Ook flaggen als de ene naam volledig in de andere zit (bv. "Kringwinkel" vs "De Kringwinkel Gent")
        if target in candidate or candidate in target:
            ratio = max(ratio, 0.85)
        if ratio >= 0.72:
            matches.append({"id": doc["id"], "name": doc["name"], "similarity": round(ratio, 2)})

    matches.sort(key=lambda m: m["similarity"], reverse=True)
    return {"matches": matches[:5]}


@router.get("/organisations/search")
@limiter.limit("60/minute")
async def search_organisations(request: Request, q: str = Query(..., min_length=2), includeInactive: bool = False):
    """Typeahead gebruikt door checkout/checkin/registratie (o.a. Checkout.jsx
    zonder debounce) — vandaar de ruimere limiet dan de andere org-endpoints."""
    statuses = ["active", "inactive"] if includeInactive else ["active"]
    regex = {"$regex": q, "$options": "i"}
    docs = await db.organisations.find(
        {"name": regex, "status": {"$in": statuses}},
        # studentCheckout wordt meegestuurd zodat de (publieke) checkout-pagina
        # meteen weet of ze de student/bestaande-gebruiker-keuze moet tonen,
        # zonder een extra call. status wordt meegestuurd zodat de UI een
        # inactieve organisatie kan aanduiden i.p.v. ze onopgemerkt te laten
        # kiezen bij een checkout/checkin met includeInactive=true.
        {"_id": 0, "id": 1, "name": 1, "category": 1, "studentCheckout": 1, "status": 1},
    ).limit(10).to_list(10)
    return docs


@router.get("/organisations/{org_id}/checkout-users")
async def list_organisation_checkout_users(org_id: str):
    """Publieke (naam-only, geen e-mail) ledenlijst van een organisatie —
    enkel gevuld voor organisaties met studentCheckout aan. Gebruikt op de
    (publieke) checkout-pagina om een 'bestaande gebruiker' te kunnen kiezen
    i.p.v. altijd de gok 'laatst actieve gebruiker' te maken (zie
    tasks.send_photo_reminders). Bewust leeg voor niet-gemarkeerde
    organisaties, zodat dit endpoint geen ledenlijst van eender welke
    organisatie kan lekken."""
    org = await db.organisations.find_one({"id": org_id}, {"_id": 0, "studentCheckout": 1})
    if not org or not org.get("studentCheckout"):
        return []
    users = []
    async for u in db.users.find(
        {"organisationId": org_id, "status": "validated"},
        {"_id": 0, "id": 1, "firstName": 1, "lastName": 1, "username": 1},
    ):
        name = f"{u.get('firstName') or ''} {u.get('lastName') or ''}".strip() or u.get("username") or "—"
        users.append({"id": u["id"], "name": name})
    return users


@router.get("/organisations/{org_id}")
@limiter.limit("30/minute")
async def get_organisation(request: Request, org_id: str):
    org = await db.organisations.find_one({"$or": [{"id": org_id}, {"slug": org_id}]})
    if not org:
        raise HTTPException(404, "Organisatie niet gevonden")
    if org["status"] not in ("active", "inactive"):
        raise HTTPException(404, "Organisatie niet beschikbaar")
    return _strip_admin_fields(strip_mongo(org))


@router.patch("/organisations/{org_id}")
async def update_organisation(
    org_id: str, body: OrgUpdate, user: dict = Depends(get_validated_user),
):
    if user["organisationId"] != org_id and user["role"] != "admin":
        raise HTTPException(403, "Niet toegestaan")
    # `exclude_unset` keeps fields the client didn't send out of the update.
    # We then drop only None values so an explicit `False` (e.g. visibleOnPartnerPage)
    # still gets persisted.
    raw = body.model_dump(exclude_unset=True)
    update = {k: v for k, v in raw.items() if v is not None}
    if not update:
        return await get_organisation(org_id)
    # Meerkeuze-categorieën: synchroon houden met 'category' (eerste keuze),
    # zodat oudere code/exports die enkel category lezen correct blijven.
    if update.get("categories") is not None:
        if not update["categories"]:
            raise HTTPException(422, "Kies minstens één categorie")
        update["category"] = update["categories"][0]
    update["updatedAt"] = now_iso()
    await db.organisations.update_one({"id": org_id}, {"$set": update})
    return await get_organisation(org_id)



# --------------------------------------------------------------------------
# JAARVERSLAG PDF
# --------------------------------------------------------------------------
A4_W, A4_H = A4
MARGIN_X = 18 * mm
FOOTER_Y = 14 * mm


def _draw_footer(c: rl_canvas.Canvas, page_num: int, total_pages: int, t: dict, year: int) -> None:
    """Footer + dunne lijn boven."""
    c.setStrokeColor(MINT)
    c.setLineWidth(0.4)
    c.line(MARGIN_X, FOOTER_Y + 5, A4_W - MARGIN_X, FOOTER_Y + 5)
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, FOOTER_Y, "In Limbo · Brussel · info@inlimbo.brussels")
    today = datetime.now().strftime("%d/%m/%Y")
    middle = f"{t['generated']} {today} · {t['title']} {year}"
    c.drawCentredString(A4_W / 2, FOOTER_Y, middle)
    c.drawRightString(A4_W - MARGIN_X, FOOTER_Y, f"{t['page']} {page_num} / {total_pages}")
    c.setFillColor(BLACK)


def _draw_header(c: rl_canvas.Canvas, t: dict, year: int, org_name: str) -> float:
    """Returns y-cursor after header."""
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(MARGIN_X, A4_H - 25 * mm, "In Limbo")
    c.setFont("Helvetica", 8)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, A4_H - 30 * mm, "Circulaire materialen · Brussel")

    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 28)
    title_y = A4_H - 50 * mm
    c.drawString(MARGIN_X, title_y, org_name[:60])

    c.setFont("Helvetica", 9)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, title_y - 6 * mm, f"{t['title'].upper()} · {year}")

    c.setStrokeColor(MINT)
    c.setLineWidth(1)
    line_y = title_y - 12 * mm
    c.line(MARGIN_X, line_y, A4_W - MARGIN_X, line_y)
    c.setFillColor(BLACK)
    return line_y - 8 * mm


def _draw_summary_grid(c: rl_canvas.Canvas, y: float, t: dict, stats: dict) -> float:
    """2x2 metrics grid. Returns new y-cursor."""
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(MINT)
    c.drawString(MARGIN_X, y, t["summary"].upper())
    c.setFillColor(BLACK)
    y -= 8 * mm

    cell_w = (A4_W - 2 * MARGIN_X) / 2
    cell_h = 28 * mm

    cells = [
        (t["platform_given"], f"{stats['platform_given_kg']:.1f} kg", f"{stats['platform_given_count']} {t['items']}"),
        (t["platform_received"], f"{stats['platform_received_kg']:.1f} kg", f"{stats['platform_received_count']} {t['items']}"),
        (t["magazijn_donated"], f"{stats['checkin_kg']:.1f} kg", f"{stats['checkin_count']} {t['items']}"),
        (t["magazijn_received"], f"{stats['checkout_kg']:.1f} kg", f"{stats['checkout_count']} {t['items']}"),
    ]

    for i, (label, big, small) in enumerate(cells):
        col = i % 2
        row = i // 2
        x = MARGIN_X + col * cell_w
        cy = y - (row + 1) * cell_h
        c.setStrokeColor(BLACK)
        c.setLineWidth(0.4)
        c.rect(x, cy, cell_w, cell_h, stroke=1, fill=0)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 8)
        c.drawString(x + 5 * mm, cy + cell_h - 7 * mm, label.upper())
        c.setFillColor(BLACK)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(x + 5 * mm, cy + cell_h - 17 * mm, big)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 9)
        c.drawString(x + 5 * mm, cy + 5 * mm, small)
        c.setFillColor(BLACK)

    return y - 2 * cell_h - 8 * mm


def _draw_co2_highlight(c: rl_canvas.Canvas, y: float, t: dict, co2_kg: float) -> float:
    """Highlighted single-line CO2 figure, mint background band, clickable
    link to the methodology page. Returns new y-cursor."""
    band_h = 16 * mm
    band_y = y - band_h
    band_w = A4_W - 2 * MARGIN_X
    c.setFillColor(MINT)
    c.rect(MARGIN_X, band_y, band_w, band_h, stroke=0, fill=1)
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGIN_X + 5 * mm, band_y + 5 * mm, f"{co2_kg:.1f} kg")
    c.setFont("Helvetica", 9)
    c.drawString(MARGIN_X + 35 * mm, band_y + 6 * mm, t["co2_saved"].upper())

    link_label = f"{t['co2_methodology_link']} →"
    c.setFont("Helvetica-Oblique", 8)
    link_x = A4_W - MARGIN_X - 5 * mm - c.stringWidth(link_label, "Helvetica-Oblique", 8)
    c.drawString(link_x, band_y + 9 * mm, link_label)

    methodology_url = f"{FRONTEND_URL}/impact-methodologie"
    url_display = methodology_url.replace("https://", "").replace("http://", "")
    c.setFont("Helvetica-Oblique", 7)
    url_x = A4_W - MARGIN_X - 5 * mm - c.stringWidth(url_display, "Helvetica-Oblique", 7)
    c.drawString(url_x, band_y + 4 * mm, url_display)

    # Whole band is clickable, links to the public methodology page.
    c.linkURL(methodology_url, (MARGIN_X, band_y, MARGIN_X + band_w, band_y + band_h), relative=0)

    return band_y - 8 * mm


def _draw_checkin_detail(
    c: rl_canvas.Canvas, y: float, t: dict, year: int, org_name: str,
    page_num: int, checkins: list, total_pages_holder: list,
) -> tuple[int, float]:
    """Renders checkin detail table with auto-pagination. Returns (page_num, y_cursor)."""
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(MINT)
    c.drawString(MARGIN_X, y, t["checkin_detail"].upper())
    c.setFillColor(BLACK)
    y -= 7 * mm

    # Column header
    col_x = [MARGIN_X, MARGIN_X + 30 * mm, MARGIN_X + 75 * mm, MARGIN_X + 110 * mm]
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(MUTED)
    c.drawString(col_x[0], y, t["date"].upper())
    c.drawString(col_x[1], y, t["material"].upper())
    c.drawString(col_x[2], y, t["weight"].upper())
    c.drawString(col_x[3], y, t["description"].upper())
    c.setFillColor(BLACK)
    y -= 2 * mm
    c.setStrokeColor(BLACK)
    c.setLineWidth(0.4)
    c.line(MARGIN_X, y, A4_W - MARGIN_X, y)
    y -= 5 * mm

    row_idx = 0
    min_y = FOOTER_Y + 12 * mm
    desc_max_chars = 45

    for ck in checkins:
        ck_date = (ck.get("createdAt") or "")[:10]
        for item in ck.get("items", []):
            if y < min_y:
                _draw_footer(c, page_num, total_pages_holder[0], t, year)
                c.showPage()
                page_num += 1
                # mini-header on follow-up pages
                c.setFont("Helvetica-Bold", 11)
                c.setFillColor(MINT)
                c.drawString(MARGIN_X, A4_H - 20 * mm, f"{t['checkin_detail'].upper()} · {org_name}")
                c.setFillColor(BLACK)
                y = A4_H - 28 * mm
                c.setFont("Helvetica-Bold", 8)
                c.setFillColor(MUTED)
                c.drawString(col_x[0], y, t["date"].upper())
                c.drawString(col_x[1], y, t["material"].upper())
                c.drawString(col_x[2], y, t["weight"].upper())
                c.drawString(col_x[3], y, t["description"].upper())
                c.setFillColor(BLACK)
                y -= 2 * mm
                c.line(MARGIN_X, y, A4_W - MARGIN_X, y)
                y -= 5 * mm
                row_idx = 0

            if row_idx % 2 == 1:
                c.setFillColor(LIGHT)
                c.rect(MARGIN_X - 1 * mm, y - 2 * mm, A4_W - 2 * MARGIN_X + 2 * mm, 6 * mm, stroke=0, fill=1)
                c.setFillColor(BLACK)

            c.setFont("Helvetica", 9)
            c.drawString(col_x[0], y, ck_date)
            c.drawString(col_x[1], y, str(item.get("material", ""))[:25])
            c.drawString(col_x[2], y, f"{float(item.get('weightKg', 0)):.2f}")
            desc = item.get("description") or t["no_description"]
            if len(desc) > desc_max_chars:
                desc = desc[: desc_max_chars - 1] + "…"
            c.drawString(col_x[3], y, desc)
            y -= 6 * mm
            row_idx += 1

    return page_num, y


def _draw_transfer_detail(
    c: rl_canvas.Canvas, y: float, t: dict, year: int, org_name: str,
    page_num: int, transfers: list, total_pages_holder: list, title_key: str,
) -> tuple[int, float]:
    """Renders a 3-column platform-transfer detail table (date / listing title / weight).
    Auto-paginates. Returns (page_num, y_cursor)."""
    if not transfers:
        return page_num, y

    min_y = FOOTER_Y + 12 * mm
    title_max_chars = 55

    def draw_header(yy: float) -> float:
        c.setFont("Helvetica-Bold", 11)
        c.setFillColor(MINT)
        c.drawString(MARGIN_X, yy, t[title_key].upper())
        c.setFillColor(BLACK)
        yy -= 7 * mm
        col_x = [MARGIN_X, MARGIN_X + 28 * mm, MARGIN_X + 68 * mm, MARGIN_X + 95 * mm]
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(MUTED)
        c.drawString(col_x[0], yy, t["date"].upper())
        c.drawString(col_x[1], yy, t["material"].upper())
        c.drawString(col_x[2], yy, t["weight"].upper())
        c.drawString(col_x[3], yy, t["listing_title"].upper())
        c.setFillColor(BLACK)
        yy -= 2 * mm
        c.setStrokeColor(BLACK)
        c.setLineWidth(0.4)
        c.line(MARGIN_X, yy, A4_W - MARGIN_X, yy)
        return yy - 5 * mm, col_x

    # Section needs at least 30mm to start; otherwise new page
    if y < min_y + 30 * mm:
        _draw_footer(c, page_num, total_pages_holder[0], t, year)
        c.showPage()
        page_num += 1
        y = A4_H - 20 * mm

    y, col_x = draw_header(y)
    row_idx = 0

    transfers_sorted = sorted(transfers, key=lambda x: x.get("createdAt") or "")
    for tr in transfers_sorted:
        if y < min_y:
            _draw_footer(c, page_num, total_pages_holder[0], t, year)
            c.showPage()
            page_num += 1
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(MINT)
            c.drawString(MARGIN_X, A4_H - 20 * mm, f"{t[title_key].upper()} · {org_name}")
            c.setFillColor(BLACK)
            y = A4_H - 28 * mm
            y, col_x = draw_header(y)
            row_idx = 0

        if row_idx % 2 == 1:
            c.setFillColor(LIGHT)
            c.rect(MARGIN_X - 1 * mm, y - 2 * mm, A4_W - 2 * MARGIN_X + 2 * mm, 6 * mm, stroke=0, fill=1)
            c.setFillColor(BLACK)

        c.setFont("Helvetica", 9)
        c.drawString(col_x[0], y, (tr.get("createdAt") or "")[:10])
        c.drawString(col_x[1], y, (tr.get("material") or "—")[:18])
        c.drawString(col_x[2], y, f"{float(tr.get('weightKg', 0)):.2f}")
        title = tr.get("listingTitle") or "—"
        if len(title) > 40:
            title = title[:39] + "…"
        c.drawString(col_x[3], y, title)
        y -= 6 * mm
        row_idx += 1

    return page_num, y - 4 * mm


@router.get("/organisations/{org_id}/stats/impact")
async def public_organisation_impact(org_id: str, year: int | None = Query(None)):
    """Publieke impact-cijfers voor een organisatie (geen login nodig) — voor
    de impact-widget op de organisatiepagina. Zonder `year` = alle tijden;
    met `year` = enkel dat kalenderjaar (herbruikbaar voor toekomstige
    per-jaar weergave).

    Telt platform_transfers (gegeven + ontvangen) + checkins + checkouts,
    zelfde opbouw als het jaarverslag en /organisations/me/stats/impact.
    """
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
    return {**combined, "year": year, "methodology": "/impact-methodologie"}


@router.get("/organisations/me/stats/available-years")
async def org_available_years(user: dict = Depends(get_validated_user)):
    """Years for which the current user's organisation has any activity."""
    if not user.get("organisationId"):
        return {"years": []}
    org_id = user["organisationId"]
    years: set[str] = set()
    cursors = [
        db.platform_transfers.find(
            {"$or": [
                {"senderOrganisationId": org_id},
                {"offererOrganisationId": org_id},
                {"receiverOrganisationId": org_id},
            ]},
            {"createdAt": 1},
        ),
        db.checkins.find({"organisationId": org_id}, {"createdAt": 1}),
        db.checkouts.find({"organisationId": org_id}, {"createdAt": 1}),
    ]
    for cur in cursors:
        async for doc in cur:
            if doc.get("createdAt"):
                years.add(doc["createdAt"][:4])
    return {"years": sorted(years, reverse=True)}


async def _generate_org_report(org_id: str, year: int, lang: str):
    org = await db.organisations.find_one({"id": org_id})
    if not org:
        raise HTTPException(404, "Organisatie niet gevonden")

    t = TRANSLATIONS.get(lang, TRANSLATIONS["nl"])
    data = await load_report_data(db, "org", org_id, year)
    platform_given = data["platform_given"]
    platform_received = data["platform_received"]
    checkins = data["checkins"]
    checkouts = data["checkouts"]
    certificate = await create_certificate(db, "org", org_id, org["name"], year, data)

    # Enrich legacy transfers without listingTitle via lookup
    missing_ids = list({
        tr["listingId"] for tr in (platform_given + platform_received)
        if not tr.get("listingTitle") and tr.get("listingId")
    })
    if missing_ids:
        title_map: dict[str, str] = {}
        async for ldoc in db.listings.find(
            {"id": {"$in": missing_ids}}, {"_id": 0, "id": 1, "title": 1},
        ):
            title_map[ldoc["id"]] = ldoc.get("title", "")
        for tr in platform_given + platform_received:
            if not tr.get("listingTitle"):
                tr["listingTitle"] = title_map.get(tr.get("listingId"), "")

    stats = {
        "platform_given_kg": round(sum(p.get("weightKg", 0) for p in platform_given), 2),
        "platform_given_count": len(platform_given),
        "platform_received_kg": round(sum(p.get("weightKg", 0) for p in platform_received), 2),
        "platform_received_count": len(platform_received),
        "checkin_kg": round(sum(c.get("totalWeightKg", 0) for c in checkins), 2),
        "checkin_count": len(checkins),
        "checkout_kg": round(sum(c.get("totalWeightKg", 0) for c in checkouts), 2),
        "checkout_count": len(checkouts),
    }

    impact_combined = summarize_report_data(data)
    stats["co2_kg"] = impact_combined["totalCo2Kg"]

    # ----- PDF generation -----
    # Build content first, count pages, then re-render to get correct "x / Y"
    def build(target_pages: int) -> bytes:
        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=A4)
        page_num = 1
        y = _draw_header(c, t, year, org["name"])
        y = _draw_summary_grid(c, y, t, stats)
        y = _draw_co2_highlight(c, y, t, stats["co2_kg"])
        total_holder = [target_pages]
        if checkins:
            page_num, y = _draw_checkin_detail(c, y, t, year, org["name"],
                                               page_num, checkins, total_holder)
        if platform_given:
            page_num, y = _draw_transfer_detail(
                c, y, t, year, org["name"], page_num, platform_given,
                total_holder, "platform_given_detail",
            )
        if platform_received:
            page_num, y = _draw_transfer_detail(
                c, y, t, year, org["name"], page_num, platform_received,
                total_holder, "platform_received_detail",
            )
        _draw_footer(c, page_num, target_pages, t, year)
        c.showPage()
        page_num += 1
        draw_certificate_page(c, certificate, t, year, org["name"])
        _draw_footer(c, page_num, target_pages, t, year)
        c.showPage()
        c.save()
        return buf.getvalue(), page_num

    # First pass: count pages
    _, pages = build(1)
    # Second pass: render with correct total pages
    pdf_bytes, _ = build(pages)

    filename = f"inlimbo-verslag-{org_id}-{year}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/organisations/me/stats/report")
async def download_org_stats_report(
    year: int = Query(...),
    lang: str = Query("nl"),
    user: dict = Depends(get_validated_user),
):
    if not user.get("organisationId"):
        raise HTTPException(400, "Geen organisatie gekoppeld aan dit account")
    return await _generate_org_report(user["organisationId"], year, lang)


@router.get("/admin/organisations/{org_id}/stats/report")
async def admin_download_org_stats_report(
    org_id: str,
    year: int = Query(...),
    lang: str = Query("nl"),
    admin: dict = Depends(get_admin_user),
):
    return await _generate_org_report(org_id, year, lang)
