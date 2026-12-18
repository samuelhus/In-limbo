"""
Eenmalig migratiescript voor de tweetalige organisatiebeschrijving
(description + descriptionFr, wederzijdse fallback, geen taalprioriteit).

Voor elke organisatie met een ingevulde description en (nog) geen
descriptionFr: kijk naar de voorkeurstaal van de eerste gebruiker van de
organisatie (oudste account op createdAt). Is die 'fr', dan gaat de
bestaande beschrijving (vermoedelijk Franstalig) naar descriptionFr en
wordt description leeggemaakt — de pagina toont dan in beide talen de
FR-tekst tot iemand de NL-variant invult. Is de voorkeurstaal 'nl' (of
onbekend), dan blijft alles ongewijzigd.

Uitvoeren op de server:
    docker compose exec backend python scripts/backfill_org_description_lang.py
"""
from __future__ import annotations
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deps import db  # noqa: E402


async def main(apply: bool = False):
    cursor = db.organisations.find({
        "description": {"$nin": [None, ""]},
        "$or": [{"descriptionFr": None}, {"descriptionFr": {"$exists": False}}, {"descriptionFr": ""}],
    })
    moved, kept, skipped = 0, 0, 0
    async for org in cursor:
        first_user = await db.users.find_one(
            {"organisationId": org["id"]},
            sort=[("createdAt", 1)],
        )
        lang = (first_user or {}).get("preferredLanguage") or "nl"
        name = org["name"]
        if lang == "fr":
            if apply:
                await db.organisations.update_one(
                    {"id": org["id"]},
                    {"$set": {"descriptionFr": org["description"], "description": "", "updatedAt": __import__("deps").now_iso()}},
                )
            print(f"  FR verplaatst: {name!r} (beschrijving -> descriptionFr, description leeg)")
            moved += 1
        else:
            print(f"  NL behouden:  {name!r} (description ongewijzigd)")
            kept += 1
    mode = "TOEGEPAST" if apply else "DRY-RUN (niets gewijzigd — voer uit met --apply)"
    print(f"\nKlaar ({mode}). {moved} org(s) naar descriptionFr verplaatst, {kept} org(s) NL behouden, {skipped} overgeslagen.")


if __name__ == "__main__":
    apply = "--apply" in sys.argv
    asyncio.run(main(apply=apply))
