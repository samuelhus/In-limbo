import os
from urllib.parse import quote

PUBLIC_ROUTES = {
    "home": {"nl": "/nl", "fr": "/fr"},
    "overOns": {"nl": "/nl/over-ons", "fr": "/fr/a-propos"},
    "partners": {"nl": "/nl/partners", "fr": "/fr/partenaires"},
    "contact": {"nl": "/nl/contact", "fr": "/fr/contact"},
    "praktischeInfo": {"nl": "/nl/praktische-info", "fr": "/fr/infos-pratiques"},
    "vrijeBijdrage": {"nl": "/nl/vrije-bijdrage", "fr": "/fr/prix-libre"},
    "nieuws": {"nl": "/nl/nieuws", "fr": "/fr/actualites"},
    "nieuwsDetail": {"nl": "/nl/nieuws/{id}", "fr": "/fr/actualites/{id}"},
    "inspiratie": {"nl": "/nl/inspiratie", "fr": "/fr/inspiration"},
    "inspiratieDetail": {"nl": "/nl/inspiratie/{id}", "fr": "/fr/inspiration/{id}"},
    "impactMethodologie": {"nl": "/nl/impact-methodologie", "fr": "/fr/methodologie-impact"},
    "catalogus": {"nl": "/nl/catalogus", "fr": "/fr/catalogue"},
    "listingDetail": {"nl": "/nl/aanbieding/{id}", "fr": "/fr/offre/{id}"},
    "organisationDetail": {"nl": "/nl/organisaties/{id}", "fr": "/fr/organisations/{id}"},
    "game": {"nl": "/nl/spel", "fr": "/fr/jeu"},
    "voorwaarden": {"nl": "/nl/voorwaarden", "fr": "/fr/conditions"},
    "privacy": {"nl": "/nl/privacy", "fr": "/fr/confidentialite"},
}


def _normalize_language(lang):
    return "fr" if isinstance(lang, str) and lang.lower().startswith("fr") else "nl"


def get_frontend_path(route_key, lang="nl", **params):
    route = PUBLIC_ROUTES[route_key]
    encoded_params = {
        key: quote(str(value), safe="")
        for key, value in params.items()
    }
    return route[_normalize_language(lang)].format(**encoded_params)


def get_frontend_url(route_key, lang="nl", base_url=None, **params):
    base = base_url if base_url is not None else os.environ.get("FRONTEND_URL", "http://localhost:3000")
    return f"{base.rstrip('/')}{get_frontend_path(route_key, lang, **params)}"
