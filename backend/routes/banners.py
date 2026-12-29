from __future__ import annotations

import html
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from banner_render import render_banner_svg
from banners import BannerTokenError, create_banner_token, verify_banner_token
from deps import db
from localized_urls import get_frontend_url
from notifications import FRONTEND_URL
from impact_data import load_organisation_impact


router = APIRouter()


async def _load_banner(org_id: str, year: int | None, lang: str = "nl"):
    org, impact = await load_organisation_impact(db, org_id, year, lang)
    impact = {**impact, "totalCo2Kg": round(float(impact["totalCo2Kg"]), 2)}
    token = create_banner_token(org["id"], year, impact["totalCo2Kg"])
    verification_url = f"{FRONTEND_URL}/banner-verificatie/{token}"
    return org, impact, verification_url


def _language(lang: str) -> str:
    return "fr" if lang == "fr" else "nl"


@router.get("/banners/organisations/{org_id}/impact", response_class=HTMLResponse)
async def impact_banner_html(
    org_id: str,
    year: int | None = Query(None),
    lang: str = Query("nl"),
):
    lang = _language(lang)
    org, _impact, _verification_url = await _load_banner(org_id, year, lang)
    query = urlencode({**({"year": year} if year is not None else {}), "lang": lang, "variant": "embedded"})
    org_url = get_frontend_url("organisationDetail", lang, id=org.get("slug") or org["id"])
    site_url = get_frontend_url("home", lang)
    alt = html.escape(f"{org['name']} - CO2-impact", quote=True)
    site_link = "Découvrir In Limbo →" if lang == "fr" else "Meer over In Limbo →"
    body = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
html, body {{ margin: 0; padding: 0; background: transparent; }}
a {{ display: block; text-decoration: none; }}
img {{ display: block; width: 100%; height: auto; }}
.site-link {{ display: inline-block; margin-top: 10px; color: #20332A; font: 14px Arial, sans-serif; }}
</style>
</head>
<body>
<a href="{html.escape(org_url, quote=True)}" target="_blank" rel="noopener noreferrer">
<img src="impact.svg?{html.escape(query, quote=True)}" alt="{alt}" />
</a>
<a class="site-link" href="{html.escape(site_url, quote=True)}" target="_blank" rel="noopener noreferrer">{site_link}</a>
</body>
</html>"""
    return HTMLResponse(body, headers={"Cache-Control": "no-store"})


@router.get("/banners/organisations/{org_id}/impact.svg")
async def impact_banner_svg(
    org_id: str,
    year: int | None = Query(None),
    lang: str = Query("nl"),
    download: bool = Query(False),
    variant: str = Query("static"),
):
    lang = _language(lang)
    if variant not in ("embedded", "static"):
        raise HTTPException(422, "Onbekende bannervariant")
    org, impact, verification_url = await _load_banner(org_id, year, lang)
    svg = render_banner_svg(
        organisation=org["name"],
        year=year,
        co2_kg=impact["totalCo2Kg"],
        verification_url=verification_url,
        lang=lang,
        variant=variant,
        site_url=get_frontend_url("home", lang),
    )
    headers = {"Cache-Control": "no-store"}
    if download:
        period = year if year is not None else "totaal"
        headers["Content-Disposition"] = f'attachment; filename="inlimbo-impact-{org["id"]}-{period}.svg"'
    return Response(svg, media_type="image/svg+xml", headers=headers)


@router.get("/banners/verify/{token}")
async def verify_banner(token: str):
    try:
        payload = verify_banner_token(token)
    except BannerTokenError as exc:
        raise HTTPException(404, "Banner niet gevonden") from exc
    org = await db.organisations.find_one(
        {"id": payload["orgId"]},
        {"_id": 0, "id": 1, "name": 1, "status": 1},
    )
    if not org or org.get("status") not in ("active", "inactive"):
        raise HTTPException(404, "Banner niet gevonden")
    return {
        "valid": True,
        "banner": {
            "organisation": org["name"],
            "year": payload["year"],
            "totalCo2Kg": payload["co2Kg"],
            "issuedAt": payload["issuedAt"],
        },
    }
