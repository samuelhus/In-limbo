from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

from deps import db, now_iso
from notifications import FRONTEND_URL
import impact as impact_calc

router = APIRouter()

A4_W, A4_H = A4
MARGIN_X = 20 * mm
BLACK = HexColor("#1A1A1A")
MUTED = HexColor("#666666")
MINT = HexColor("#4A5D4E")


def _year_filter(year: int) -> dict:
    return {"$gte": f"{year}-01-01", "$lt": f"{year + 1}-01-01"}


async def load_report_data(db, subject_type: str, subject_id: str, year: int) -> dict:
    date_filter = _year_filter(year)
    if subject_type == "org":
        transfers = await db.platform_transfers.find(
            {
                "$or": [
                    {"senderOrganisationId": subject_id},
                    {"offererOrganisationId": subject_id},
                    {"receiverOrganisationId": subject_id},
                ],
                "createdAt": date_filter,
            },
            {"_id": 0},
        ).to_list(10000)
        platform_given = [
            doc for doc in transfers
            if doc.get("senderOrganisationId") == subject_id
            or doc.get("offererOrganisationId") == subject_id
        ]
        platform_received = [
            doc for doc in transfers
            if doc.get("receiverOrganisationId") == subject_id
        ]
        checkins = await db.checkins.find(
            {"organisationId": subject_id, "createdAt": date_filter},
            {"_id": 0},
        ).sort("createdAt", 1).to_list(10000)
        checkouts = await db.checkouts.find(
            {"organisationId": subject_id, "createdAt": date_filter},
            {"_id": 0},
        ).sort("createdAt", 1).to_list(10000)
    else:
        listing_ids = [
            doc["id"]
            async for doc in db.listings.find({"userId": subject_id}, {"id": 1})
        ]
        if listing_ids:
            transfers = await db.platform_transfers.find(
                {"listingId": {"$in": listing_ids}, "createdAt": date_filter},
                {"_id": 0},
            ).to_list(10000)
        else:
            transfers = []
        platform_given = transfers
        platform_received = []
        checkins = await db.checkins.find(
            {"donateurUserId": subject_id, "createdAt": date_filter},
            {"_id": 0},
        ).sort("createdAt", 1).to_list(10000)
        checkouts = []

    source = [("platform_transfers", doc) for doc in transfers]
    source.extend(("checkins", doc) for doc in checkins)
    source.extend(("checkouts", doc) for doc in checkouts)
    return {
        "platform_given": platform_given,
        "platform_received": platform_received,
        "checkins": checkins,
        "checkouts": checkouts,
        "source": source,
    }


def summarize_report_data(data: dict) -> dict:
    return impact_calc.combine(
        impact_calc.summarize_flat(data["platform_given"] + data["platform_received"]),
        impact_calc.summarize_nested(data["checkins"]),
        impact_calc.summarize_nested(data["checkouts"]),
    )


def _canonical(doc: dict) -> str:
    clean = {key: value for key, value in doc.items() if key != "_id"}
    return json.dumps(clean, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def _fingerprint(collection: str, doc: dict) -> dict:
    digest = hashlib.sha256(_canonical(doc).encode("utf-8")).hexdigest()
    return {"collection": collection, "id": doc.get("id"), "hash": digest}


def _fingerprint_source(source: list) -> list:
    return [_fingerprint(collection, doc) for collection, doc in source]


async def create_certificate(db, subject_type: str, subject_id: str, subject_name: str, year: int, data: dict) -> dict:
    impact = summarize_report_data(data)
    doc = {
        "id": str(uuid.uuid4()),
        "subjectType": subject_type,
        "subjectId": subject_id,
        "subjectName": subject_name,
        "year": year,
        "partial": year == datetime.now(timezone.utc).year,
        "issuedAt": now_iso(),
        "status": "active",
        "impact": impact,
        "source": _fingerprint_source(data["source"]),
    }
    await db.certificates.insert_one(doc)
    return doc


def _public_certificate(cert: dict) -> dict:
    impact = cert.get("impact", {})
    return {
        "subjectType": cert.get("subjectType"),
        "subjectName": cert.get("subjectName"),
        "year": cert.get("year"),
        "partial": cert.get("partial", False),
        "issuedAt": cert.get("issuedAt"),
        "totalWeightKg": impact.get("totalWeightKg", 0),
        "totalCo2Kg": impact.get("totalCo2Kg", 0),
    }


async def verify_certificate(db, certificate_id: str) -> dict:
    cert = await db.certificates.find_one({"id": certificate_id}, {"_id": 0})
    if not cert:
        return {"valid": False, "reason": "not_found"}
    if cert.get("status") != "active":
        reason = cert.get("invalidReason") or "revoked"
        return {"valid": False, "reason": reason, "certificate": _public_certificate(cert)}

    data = await load_report_data(db, cert["subjectType"], cert["subjectId"], cert["year"])
    current = {
        (collection, doc.get("id")): _fingerprint(collection, doc)["hash"]
        for collection, doc in data["source"]
    }
    for entry in cert.get("source", []):
        key = (entry["collection"], entry["id"])
        if key not in current or current[key] != entry["hash"]:
            await db.certificates.update_one(
                {"id": certificate_id},
                {"$set": {
                    "status": "invalid",
                    "invalidReason": "data_changed",
                    "invalidatedAt": now_iso(),
                }},
            )
            return {"valid": False, "reason": "data_changed", "certificate": _public_certificate(cert)}

    return {"valid": True, "reason": "valid", "certificate": _public_certificate(cert)}


@router.get("/certificates/verify/{certificate_id}")
async def verify_certificate_route(certificate_id: str):
    result = await verify_certificate(db, certificate_id)
    if result["reason"] == "not_found":
        raise HTTPException(404, "Certificaat niet gevonden")
    return result


def _qr_drawing(value: str, size: float) -> Drawing:
    qr = QrCodeWidget(value)
    qr.barWidth = 2
    qr.barHeight = 2
    bounds = qr.getBounds()
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    drawing = Drawing(size, size)
    drawing.add(qr)
    drawing.scale(size / width, size / height)
    return drawing


def draw_certificate_page(c: rl_canvas.Canvas, certificate: dict, t: dict, year: int, subject_name: str) -> None:
    impact = certificate.get("impact", {})
    issued = (certificate.get("issuedAt") or "")[:10]
    verification_url = f"{FRONTEND_URL}/verificatie/{certificate['id']}"

    c.setFont("Helvetica-Bold", 16)
    c.setFillColor(MINT)
    c.drawString(MARGIN_X, A4_H - 20 * mm, t["certificate_title"].upper())
    c.setFillColor(BLACK)
    c.setFont("Helvetica", 11)
    c.drawString(MARGIN_X, A4_H - 29 * mm, subject_name)
    c.setFont("Helvetica", 9)
    c.drawString(MARGIN_X, A4_H - 36 * mm, f"{t['year']}: {year}")
    c.drawString(MARGIN_X, A4_H - 43 * mm, f"{t['certificate_issued']}: {issued}")
    if certificate.get("partial"):
        c.drawString(MARGIN_X, A4_H - 50 * mm, f"{t['certificate_partial']} {issued}")

    qr_size = 35 * mm
    qr_x = A4_W - MARGIN_X - qr_size
    qr_y = A4_H - 20 * mm - qr_size
    renderPDF.draw(_qr_drawing(verification_url, qr_size), c, qr_x, qr_y)
    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawRightString(A4_W - MARGIN_X, qr_y - 4 * mm, t["certificate_qr"])
    c.setFillColor(BLACK)

    y = A4_H - 62 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(MARGIN_X, y, f"{t['certificate_total_weight']}: {impact.get('totalWeightKg', 0):.2f} kg")
    y -= 7 * mm
    c.drawString(MARGIN_X, y, f"{t['co2_saved']}: {impact.get('totalCo2Kg', 0):.2f} kg CO2-eq")
    y -= 10 * mm

    col_x = [MARGIN_X, MARGIN_X + 65 * mm, MARGIN_X + 105 * mm]
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(MUTED)
    c.drawString(col_x[0], y, t["material"].upper())
    c.drawString(col_x[1], y, t["weight"].upper())
    c.drawString(col_x[2], y, t["certificate_co2"].upper())
    c.setFillColor(BLACK)
    y -= 5 * mm

    by_category = impact.get("byCategory", {})
    if not by_category:
        c.setFont("Helvetica", 9)
        c.drawString(MARGIN_X, y, t["no_description"])
    else:
        for material in sorted(by_category):
            bucket = by_category[material]
            c.setFont("Helvetica", 9)
            c.drawString(col_x[0], y, str(material)[:30])
            c.drawString(col_x[1], y, f"{bucket.get('weightKg', 0):.2f}")
            c.drawString(col_x[2], y, f"{bucket.get('co2Kg', 0):.2f}")
            y -= 6 * mm

    c.setFont("Helvetica", 7)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_X, 20 * mm, f"{t['certificate_id']}: {certificate['id']}")
