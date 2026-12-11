"""
Noodherstel: zet het wachtwoord van een admin-account opnieuw.

Dit is de vervanging van het oude seed.py-gedrag dat het admin-wachtwoord bij
elke boot terug naar de env/default-waarde forceerde — dat was een persistente
achterdeur (elke wachtwoordwijziging via de app werd bij de volgende herstart
ongedaan gemaakt), zie seed.py. Wachtwoord kwijt? Draai dit script handmatig.

Uitvoeren op de server:
    docker compose exec backend python scripts/reset_admin_password.py

Of niet-interactief (bv. vanuit een deploy-script):
    docker compose exec -T \
        -e ADMIN_EMAIL=admin@inlimbo.be -e ADMIN_PASSWORD='nieuw wachtwoord' \
        backend python scripts/reset_admin_password.py

Let op: bestaande sessies (JWT-cookie, 7 dagen geldig) blijven na een
wachtwoordwijziging geldig. Bij een vermoeden van compromittering eerst dit
script draaien én de container herstarten met een nieuw JWT_SECRET (dat
invalideert alle tokens tegelijk).
"""
from __future__ import annotations
import asyncio
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from auth import hash_password  # noqa: E402
from deps import db, now_iso  # noqa: E402


async def main() -> None:
    email = (os.environ.get("ADMIN_EMAIL") or input("E-mail van het admin-account: ")).strip().lower()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Nieuw wachtwoord: ")

    if len(password) < 8:
        print("Geweigerd: wachtwoord is korter dan 8 tekens.")
        sys.exit(1)

    user = await db.users.find_one({"email": email, "role": "admin"})
    if not user:
        print(f"Geen admin-account gevonden voor {email!r}.")
        sys.exit(1)

    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"passwordHash": hash_password(password), "updatedAt": now_iso()}},
    )
    print(f"Wachtwoord van {email} gewijzigd.")
    print("Onthoud: bestaande sessies blijven geldig tot hun JWT vervalt (max 7 dagen).")
    print("Bij vermoeden van compromittering: herstart ook met een nieuw JWT_SECRET.")


if __name__ == "__main__":
    asyncio.run(main())
