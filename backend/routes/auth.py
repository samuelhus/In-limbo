"""Auth endpoints: registratie, login, logout, current user, password reset."""
import os
import secrets
import uuid
import asyncio
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, HTTPException, Depends, Response, Request, Body
from slowapi.util import get_remote_address

from deps import db, now_iso, strip_mongo, limiter, generate_unique_org_slug, KIOSK_EMAIL
from models import (
    RegisterNewOrg, RegisterExistingOrg, RegisterDonateur, LoginRequest,
    KioskLoginRequest, PasswordResetRequest, PasswordResetConfirm,
)
from auth import (
    hash_password, verify_password, create_access_token, create_kiosk_token,
    set_auth_cookie, clear_auth_cookie, get_current_user, verify_kiosk_password,
    KIOSK_SESSION_MINUTES,
)
from email_templates import build_email
from notifications import (
    notify_admins_new_registration, send_email, FRONTEND_URL, pick_lang,
    sync_user_to_resend,
)

router = APIRouter()


RATE_LIMIT_MSG = "Te veel inlogpogingen. Probeer het over een minuut opnieuw."


def get_lang(request: Request) -> str:
    lang = request.headers.get("Accept-Language", "nl")
    if lang.startswith("fr"):
        return "fr"
    return "nl"


MESSAGES = {
    "terms_required": {
        "nl": "Je moet de voorwaarden aanvaarden",
        "fr": "Vous devez accepter les conditions",
    },
    "email_exists": {
        "nl": "Dit e-mailadres is al geregistreerd",
        "fr": "Cette adresse e-mail est déjà enregistrée",
    },
    "username_exists": {
        "nl": "Deze gebruikersnaam is al in gebruik",
        "fr": "Ce nom d'utilisateur est déjà utilisé",
    },
    "org_not_found": {
        "nl": "Organisatie niet gevonden of niet gevalideerd",
        "fr": "Organisation introuvable ou non validée",
    },
    "login_failed": {
        "nl": "Onjuist e-mailadres of wachtwoord",
        "fr": "Adresse e-mail ou mot de passe incorrect",
    },
    "reset_invalid": {
        "nl": "Ongeldige of verlopen resetlink.",
        "fr": "Lien de réinitialisation invalide ou expiré.",
    },
    "reset_expired": {
        "nl": "Deze resetlink is verlopen. Vraag een nieuwe aan.",
        "fr": "Ce lien de réinitialisation a expiré. Veuillez en demander un nouveau.",
    },
}


def msg(key: str, request: Request) -> str:
    return MESSAGES[key][get_lang(request)]


@router.post("/auth/register/new-org")
@limiter.limit("10/minute")
async def register_new_org(request: Request, body: RegisterNewOrg = Body(...), response: Response = None):
    if not body.acceptedTerms:
        raise HTTPException(status_code=400, detail=msg("terms_required", request))

    email = body.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=409, detail=msg("email_exists", request))

    org_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    now = now_iso()
    slug = await generate_unique_org_slug(db, body.orgName)

    # Meerdere categorieën tegelijk aanvinkbaar; leeg/afwezig → [orgCategory]
    # (achterwaarts compatibel). 'category' blijft de eerste hoofdcategorie.
    org_categories = list(body.orgCategories or []) or ([body.orgCategory] if body.orgCategory else [])
    if not org_categories:
        raise HTTPException(422, "Kies minstens één categorie")

    await db.organisations.insert_one({
        "id": org_id,
        "slug": slug,
        "name": body.orgName,
        "description": body.orgDescription,
        "category": org_categories[0],
        "categories": org_categories,
        "address": body.orgAddress,
        "website": body.orgWebsite,
        "visibleOnPartnerPage": body.orgVisibleOnPartnerPage,
        "photos": [],
        # Enkel een admin kan dit nadien aanzetten (zie AdminOrgUpdate) —
        # elke nieuwe registratie start hier dus expliciet uitgevinkt.
        "studentCheckout": False,
        "status": "pending",
        "rejectionReason": None,
        "createdAt": now,
        "updatedAt": now,
    })

    await db.users.insert_one({
        "id": user_id,
        "email": email,
        "passwordHash": hash_password(body.password),
        "firstName": body.firstName,
        "lastName": body.lastName,
        "phone": body.phone,
        "role": "user",
        "status": "pending",
        "rejectionReason": None,
        "organisationId": org_id,
        "dateLastLogin": None,
        "createdAt": now,
        "preferredLanguage": body.preferredLanguage,
    })

    token = create_access_token(user_id, email, "user")
    set_auth_cookie(response, token)
    asyncio.create_task(sync_user_to_resend(db, user_id, email))
    asyncio.create_task(notify_admins_new_registration(
        db=db,
        new_user_firstName=body.firstName,
        new_user_lastName=body.lastName,
        new_user_email=email,
        org_name=body.orgName,
        registration_type="new-org",
    ))
    return {"ok": True, "userId": user_id, "organisationId": org_id, "status": "pending"}


@router.post("/auth/register/existing-org")
@limiter.limit("10/minute")
async def register_existing_org(request: Request, body: RegisterExistingOrg = Body(...), response: Response = None):
    if not body.acceptedTerms:
        raise HTTPException(status_code=400, detail=msg("terms_required", request))

    email = body.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=409, detail=msg("email_exists", request))

    org = await db.organisations.find_one({"id": body.organisationId})
    if not org or org["status"] not in ("active",):
        raise HTTPException(status_code=404, detail=msg("org_not_found", request))

    user_id = str(uuid.uuid4())
    now = now_iso()
    await db.users.insert_one({
        "id": user_id,
        "email": email,
        "passwordHash": hash_password(body.password),
        "firstName": body.firstName,
        "lastName": body.lastName,
        "phone": body.phone,
        "role": "user",
        "status": "pending",
        "rejectionReason": None,
        "organisationId": body.organisationId,
        "dateLastLogin": None,
        "createdAt": now,
        "preferredLanguage": body.preferredLanguage,
    })

    token = create_access_token(user_id, email, "user")
    set_auth_cookie(response, token)
    asyncio.create_task(sync_user_to_resend(db, user_id, email))
    asyncio.create_task(notify_admins_new_registration(
        db=db,
        new_user_firstName=body.firstName,
        new_user_lastName=body.lastName,
        new_user_email=email,
        org_name=org["name"],
        registration_type="existing-org",
    ))
    return {"ok": True, "userId": user_id, "status": "pending"}


@router.post("/auth/register/donateur")
@limiter.limit("10/minute")
async def register_donateur(request: Request, body: RegisterDonateur = Body(...), response: Response = None):
    if not body.acceptedTerms:
        raise HTTPException(400, msg("terms_required", request))
    email = body.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(409, msg("email_exists", request))
    # Enkel checken als er een username is (bedrijfs-donateurs hebben er geen
    # — anders zou elke tweede bedrijfs-donateur onterecht botsen op de
    # eerste, want die hebben allebei username=None in de database).
    if body.username and await db.users.find_one({"username": body.username}):
        raise HTTPException(409, msg("username_exists", request))
    user_id = str(uuid.uuid4())
    now = now_iso()
    await db.users.insert_one({
        "id": user_id,
        "email": email,
        "passwordHash": hash_password(body.password),
        "username": body.username or None,
        "firstName": body.firstName,
        "lastName": None,
        "phone": None,
        "role": "donateur",
        "status": "validated",
        "rejectionReason": None,
        "organisationId": None,
        "dateLastLogin": None,
        "createdAt": now,
        "preferredLanguage": body.preferredLanguage,
        "donorType": body.donorType,
        "companyName": body.companyName,
    })
    token = create_access_token(user_id, email, "donateur")
    set_auth_cookie(response, token)
    asyncio.create_task(sync_user_to_resend(db, user_id, email))
    return {"ok": True, "userId": user_id, "status": "validated"}


@router.post("/auth/login")
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest = Body(...), response: Response = None):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user["passwordHash"]):
        raise HTTPException(status_code=401, detail=msg("login_failed", request))
    if user.get("role") == "kiosk":
        raise HTTPException(status_code=403, detail="Kiosk-account kan niet via gewone login")

    now = now_iso()
    await db.users.update_one({"id": user["id"]}, {"$set": {"dateLastLogin": now}})

    # Een login is bewijs van activiteit: reactiveer de organisatie indien die
    # door de nachtelijke job als inactief was gemarkeerd (zie tasks.mark_inactive_orgs).
    org_id = user.get("organisationId")
    if org_id:
        await db.organisations.update_one(
            {"id": org_id, "status": "inactive"},
            {"$set": {"status": "active", "updatedAt": now}},
        )

    token = create_access_token(
        user["id"], user["email"], user["role"],
        token_version=user.get("tokenVersion", 0),
    )
    set_auth_cookie(response, token)
    user = strip_mongo(dict(user))
    return user


@router.post("/auth/logout")
async def logout(response: Response):
    clear_auth_cookie(response)
    return {"ok": True}


@router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return strip_mongo(dict(user))


@router.post("/auth/kiosk-login")
@limiter.limit("5/minute")
async def kiosk_login(request: Request, body: KioskLoginRequest, response: Response = None):
    settings = await db.kiosk_settings.find_one({"_id": "kiosk_auth"})
    password_hash = (settings or {}).get("passwordHash")
    configured_password = os.environ.get("KIOSK_MODE_PASSWORD")
    if password_hash:
        valid = verify_password(body.password, password_hash)
    elif configured_password:
        valid = verify_kiosk_password(body.password, configured_password)
    else:
        raise HTTPException(status_code=503, detail="Kiosk-login is niet geconfigureerd")
    if not valid:
        raise HTTPException(status_code=401, detail="Ongeldig kiosk-wachtwoord")

    kiosk_user = await db.users.find_one({"email": KIOSK_EMAIL, "role": "kiosk"})
    if not kiosk_user:
        raise HTTPException(500, "Kiosk-account niet gevonden — controleer of seed.py is uitgevoerd")
    session_version = (settings or {}).get("sessionVersion", 0)
    token = create_kiosk_token(
        kiosk_user["id"],
        kiosk_user["email"],
        session_version=session_version,
    )
    set_auth_cookie(response, token, max_age_minutes=KIOSK_SESSION_MINUTES)
    return strip_mongo(dict(kiosk_user))



# --------------------------------------------------------------------------
# Wachtwoord vergeten / reset
# --------------------------------------------------------------------------
SAFE_FORGOT_RESPONSE = {
    "ok": True,
    "message": "Als dit e-mailadres bestaat, sturen we een resetlink.",
}


@router.post("/auth/forgot-password")
@limiter.limit("5/minute")
async def forgot_password(request: Request, body: PasswordResetRequest = Body(...)):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user:
        return SAFE_FORGOT_RESPONSE

    # Oude tokens van deze user opruimen (single active token per user)
    await db.password_resets.delete_many({"userId": user["id"]})

    token = secrets.token_urlsafe(32)
    now = now_iso()
    expires_dt = datetime.now(timezone.utc) + timedelta(hours=24)

    await db.password_resets.insert_one({
        "token": token,
        "userId": user["id"],
        "email": email,
        "createdAt": now,
        "expiresAt": expires_dt,
        "expiresAtIso": expires_dt.isoformat(),
        "used": False,
    })

    reset_url = f"{FRONTEND_URL}/wachtwoord-reset?token={token}"
    first = user.get("firstName") or user.get("username") or "daar"
    first_fr = user.get("firstName") or user.get("username") or ""
    lang = pick_lang(user)
    if lang == "fr":
        fallback = {
            "title": "Réinitialiser votre mot de passe",
            "subject": "Réinitialiser votre mot de passe — In Limbo",
            "body_lines": [
                f"Bonjour {first_fr},",
                "Vous avez demandé à réinitialiser votre mot de passe.",
                "Cliquez sur le bouton ci-dessous pour définir un nouveau mot de passe. Ce lien est valable 24 heures.",
                "Si vous n'êtes pas à l'origine de cette demande, vous pouvez ignorer cet e-mail.",
            ],
            "cta_text": "Définir un nouveau mot de passe →",
            "cta_url": reset_url,
        }
    else:
        fallback = {
            "title": "Wachtwoord opnieuw instellen",
            "subject": "Wachtwoord opnieuw instellen — In Limbo",
            "body_lines": [
                f"Dag {first},",
                "Je hebt gevraagd om je wachtwoord opnieuw in te stellen.",
                "Klik op onderstaande knop om een nieuw wachtwoord in te stellen. De link is 24 uur geldig.",
                "Als je dit niet zelf hebt aangevraagd, kan je deze e-mail negeren.",
            ],
            "cta_text": "Stel nieuw wachtwoord in →",
            "cta_url": reset_url,
        }
    html, subject = await build_email(
        "password_reset_request", lang,
        {"first": first, "first_fr": first_fr}, db, fallback,
    )
    asyncio.create_task(send_email(
        to_email=email,
        subject=subject,
        html_content=html,
        db=db,
        urgent=True,
    ))
    return SAFE_FORGOT_RESPONSE


@router.post("/auth/reset-password")
@limiter.limit("10/minute")
async def reset_password(request: Request, body: PasswordResetConfirm = Body(...)):
    record = await db.password_resets.find_one({"token": body.token, "used": False})
    if not record:
        raise HTTPException(400, msg("reset_invalid", request))

    expires_at = record.get("expiresAt")
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    elif expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at is None or datetime.now(timezone.utc) > expires_at:
        await db.password_resets.delete_one({"token": body.token})
        raise HTTPException(400, msg("reset_expired", request))

    new_hash = hash_password(body.newPassword)
    await db.users.update_one(
        {"id": record["userId"]},
        {
            "$set": {"passwordHash": new_hash, "updatedAt": now_iso()},
            "$inc": {"tokenVersion": 1},
        },
    )

    # Single-use: token verwijderen na succes
    await db.password_resets.delete_one({"token": body.token})

    user = await db.users.find_one({"id": record["userId"]})
    if user:
        first = user.get("firstName") or user.get("username") or "daar"
        first_fr = user.get("firstName") or user.get("username") or ""
        lang = pick_lang(user)
        if lang == "fr":
            fallback = {
                "title": "Mot de passe modifié",
                "subject": "Votre mot de passe a été modifié — In Limbo",
                "body_lines": [
                    f"Bonjour {first_fr},",
                    "Votre mot de passe a été modifié avec succès.",
                    "Si vous n'êtes pas à l'origine de ce changement, contactez-nous immédiatement via info@inlimbo.be.",
                ],
                "cta_text": "Se connecter →",
                "cta_url": f"{FRONTEND_URL}/login",
            }
        else:
            fallback = {
                "title": "Wachtwoord gewijzigd",
                "subject": "Je wachtwoord is gewijzigd — In Limbo",
                "body_lines": [
                    f"Dag {first},",
                    "Je wachtwoord is succesvol gewijzigd.",
                    "Als je dit niet zelf hebt gedaan, neem dan onmiddellijk contact op via info@inlimbo.be.",
                ],
                "cta_text": "Inloggen →",
                "cta_url": f"{FRONTEND_URL}/login",
            }
        html, subject = await build_email(
            "password_reset_confirmation", lang,
            {"first": first, "first_fr": first_fr}, db, fallback,
        )
        asyncio.create_task(send_email(
            to_email=user["email"],
            subject=subject,
            html_content=html,
            db=db,
            urgent=True,
        ))

    return {"ok": True, "message": "Wachtwoord succesvol gewijzigd."}
