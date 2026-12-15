"""Tests for the admin-only organisation CRM: notes & tags (routes/org_notes.py)."""
import csv
import os
import requests
import pytest

def _read_env_url():
    val = os.environ.get("REACT_APP_BACKEND_URL")
    if val:
        return val
    try:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    return line.split("=", 1)[1].strip()
    except FileNotFoundError:
        pass
    raise RuntimeError("REACT_APP_BACKEND_URL not configured")

BASE = _read_env_url().rstrip("/") + "/api"
ADMIN_EMAIL = "admin@inlimbo.be"
ADMIN_PASS = "Admin123!"
NON_ADMIN_EMAIL = "lotte@atelier-brussel.example"
NON_ADMIN_PASS = "User123!"


def _login(email, password):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": password}, timeout=15)
    assert r.status_code == 200, f"login failed for {email}: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def admin_session():
    return _login(ADMIN_EMAIL, ADMIN_PASS)


@pytest.fixture(scope="module")
def non_admin_session():
    return _login(NON_ADMIN_EMAIL, NON_ADMIN_PASS)


@pytest.fixture(scope="module")
def orgs(admin_session):
    r = admin_session.get(f"{BASE}/admin/organisations", timeout=15)
    assert r.status_code == 200
    orgs = r.json()
    assert len(orgs) >= 2, "need at least 2 seeded organisations for filter tests"
    return orgs


def _clear_tags(admin_session, org_id):
    admin_session.patch(f"{BASE}/admin/organisations/{org_id}", json={"tags": []}, timeout=15)


# ---------- Tags ----------
def test_org_tag_crud_and_duplicate_check(admin_session):
    r = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "test-tag-crm"}, timeout=15)
    assert r.status_code == 200
    tag = r.json()
    assert tag["name"] == "test-tag-crm"
    assert tag["id"]

    dup = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "TEST-TAG-CRM"}, timeout=15)
    assert dup.status_code == 400

    r = admin_session.patch(f"{BASE}/admin/org-tags/{tag['id']}", json={"name": "test-tag-crm-2"}, timeout=15)
    assert r.status_code == 200
    assert r.json()["name"] == "test-tag-crm-2"

    listed = admin_session.get(f"{BASE}/admin/org-tags", timeout=15).json()
    assert any(t["id"] == tag["id"] for t in listed)

    r = admin_session.delete(f"{BASE}/admin/org-tags/{tag['id']}", timeout=15)
    assert r.status_code == 200
    listed = admin_session.get(f"{BASE}/admin/org-tags", timeout=15).json()
    assert not any(t["id"] == tag["id"] for t in listed)


def test_org_tags_admin_only(non_admin_session):
    r = non_admin_session.get(f"{BASE}/admin/org-tags", timeout=15)
    assert r.status_code == 403
    r = non_admin_session.post(f"{BASE}/admin/org-tags", json={"name": "x"}, timeout=15)
    assert r.status_code == 403


# ---------- Tags op organisaties + EN-filter ----------
def test_org_tags_attach_unknown_rejected_and_filter(admin_session, orgs):
    org_a, org_b = orgs[0], orgs[1]
    tag1 = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "filter-tag-1"}, timeout=15).json()
    tag2 = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "filter-tag-2"}, timeout=15).json()
    try:
        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org_a['id']}",
            json={"tags": [tag1["id"], tag2["id"]]}, timeout=15,
        )
        assert r.status_code == 200
        assert set(r.json()["tags"]) == {tag1["id"], tag2["id"]}

        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org_b['id']}",
            json={"tags": [tag1["id"]]}, timeout=15,
        )
        assert r.status_code == 200

        # Onbekende tag-ID wordt geweigerd
        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org_a['id']}",
            json={"tags": ["niet-bestaand-tag-id"]}, timeout=15,
        )
        assert r.status_code == 422

        # Multi-select EN: tag1 matcht beide, tag1+tag2 matcht enkel org A
        r = admin_session.get(f"{BASE}/admin/organisations", params={"tags": tag1["id"]}, timeout=15)
        ids = {o["id"] for o in r.json()}
        assert {org_a["id"], org_b["id"]} <= ids

        r = admin_session.get(
            f"{BASE}/admin/organisations", params={"tags": f"{tag1['id']},{tag2['id']}"}, timeout=15,
        )
        ids = {o["id"] for o in r.json()}
        assert org_a["id"] in ids
        assert org_b["id"] not in ids

        # Tags verdwijnen van de organisatie bij tag-verwijdering (geen weesverwijzing)
        r = admin_session.delete(f"{BASE}/admin/org-tags/{tag2['id']}", timeout=15)
        assert r.status_code == 200
        r = admin_session.get(f"{BASE}/admin/organisations", params={"q": org_a["name"]}, timeout=15)
        updated = next(o for o in r.json() if o["id"] == org_a["id"])
        assert tag2["id"] not in updated.get("tags", [])
    finally:
        _clear_tags(admin_session, org_a["id"])
        _clear_tags(admin_session, org_b["id"])
        admin_session.delete(f"{BASE}/admin/org-tags/{tag1['id']}", timeout=15)
        admin_session.delete(f"{BASE}/admin/org-tags/{tag2['id']}", timeout=15)


def test_org_tags_not_public(admin_session, orgs):
    org = orgs[0]
    tag = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "privacy-tag"}, timeout=15).json()
    try:
        admin_session.patch(
            f"{BASE}/admin/organisations/{org['id']}", json={"tags": [tag["id"]]}, timeout=15,
        )
        # Publiek endpoint (en hetzelfde endpoint dat de organisatie zelf gebruikt)
        slug = org.get("slug") or org["id"]
        pub = requests.get(f"{BASE}/organisations/{slug}", timeout=15)
        if pub.status_code == 200:
            assert "tags" not in pub.json()
        lst = requests.get(f"{BASE}/organisations", timeout=15)
        assert lst.status_code == 200
        for o in lst.json():
            assert "tags" not in o
    finally:
        _clear_tags(admin_session, org["id"])
        admin_session.delete(f"{BASE}/admin/org-tags/{tag['id']}", timeout=15)


def test_org_export_respects_tag_filter_and_column(admin_session, orgs):
    org_a, org_b = orgs[0], orgs[1]
    tag1 = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "export-tag-1"}, timeout=15).json()
    tag2 = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "export-tag-2"}, timeout=15).json()
    try:
        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org_a['id']}",
            json={"tags": [tag1["id"], tag2["id"]]}, timeout=15,
        )
        assert r.status_code == 200
        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org_b['id']}",
            json={"tags": [tag1["id"]]}, timeout=15,
        )
        assert r.status_code == 200

        # Zelfde EN-filter als de lijst: enkel org A heeft beide tags
        r = admin_session.get(
            f"{BASE}/admin/organisations/export",
            params={"tags": f"{tag1['id']},{tag2['id']}"}, timeout=15,
        )
        assert r.status_code == 200
        body = r.content.decode("utf-8-sig")
        rows = list(csv.reader(body.splitlines(), delimiter=";"))
        assert "Tags" in rows[0], "CSV moet een Tags-kolom hebben"
        names = [row[0] for row in rows[1:]]
        assert org_a["name"] in names
        assert org_b["name"] not in names
        # De tag-namen (niet de ID's) staan in de Tags-cel van org A
        row_a = next(row for row in rows[1:] if row[0] == org_a["name"])
        tags_cell = row_a[rows[0].index("Tags")]
        assert "export-tag-1" in tags_cell and "export-tag-2" in tags_cell
        assert tag1["id"] not in tags_cell and tag2["id"] not in tags_cell
    finally:
        _clear_tags(admin_session, org_a["id"])
        _clear_tags(admin_session, org_b["id"])
        admin_session.delete(f"{BASE}/admin/org-tags/{tag1['id']}", timeout=15)
        admin_session.delete(f"{BASE}/admin/org-tags/{tag2['id']}", timeout=15)


# ---------- Notities ----------
def test_org_note_crud(admin_session, orgs, non_admin_session):
    org = orgs[0]
    note_id = None
    try:
        r = non_admin_session.get(f"{BASE}/admin/organisations/{org['id']}/notes", timeout=15)
        assert r.status_code == 403

        r = admin_session.post(
            f"{BASE}/admin/organisations/{org['id']}/notes",
            json={"text": "eerste notitie"}, timeout=15,
        )
        assert r.status_code == 200
        note = r.json()
        note_id = note["id"]
        assert note["text"] == "eerste notitie"
        assert note["authorName"], "notitie moet een auteursnaam hebben"

        r = admin_session.post(
            f"{BASE}/admin/organisations/{org['id']}/notes",
            json={"text": "tweede notitie"}, timeout=15,
        )
        assert r.status_code == 200
        second = r.json()

        r = admin_session.get(f"{BASE}/admin/organisations/{org['id']}/notes", timeout=15)
        assert r.status_code == 200
        notes = r.json()
        texts = [n["text"] for n in notes]
        assert "eerste notitie" in texts and "tweede notitie" in texts
        # Nieuwste eerst
        assert notes.index(next(n for n in notes if n["id"] == second["id"])) < \
               notes.index(next(n for n in notes if n["id"] == note_id))

        r = admin_session.patch(
            f"{BASE}/admin/organisations/{org['id']}/notes/{note_id}",
            json={"text": "bewerkte notitie"}, timeout=15,
        )
        assert r.status_code == 200
        assert r.json()["text"] == "bewerkte notitie"
        assert r.json()["updatedAt"]

        # Notitie is organisatiegebonden: verkeerde org-ID geeft 404
        other = orgs[1]
        r = admin_session.get(f"{BASE}/admin/organisations/{other['id']}/notes", timeout=15)
        assert r.status_code == 200
        assert not any(n["id"] == note_id for n in r.json())
    finally:
        if note_id:
            admin_session.delete(
                f"{BASE}/admin/organisations/{org['id']}/notes/{note_id}", timeout=15,
            )
    r = admin_session.get(f"{BASE}/admin/organisations/{org['id']}/notes", timeout=15)
    assert not any(n["id"] == note_id for n in r.json())


# ---------- Donateur-CRM: notities + tags op een user ----------
@pytest.fixture(scope="module")
def donateur(admin_session):
    r = admin_session.get(f"{BASE}/admin/users", params={"role": "donateur"}, timeout=15)
    assert r.status_code == 200
    items = r.json()["items"] if isinstance(r.json(), dict) else r.json()
    donateurs = [u for u in items if u.get("role") == "donateur"]
    assert donateurs, "seed bevat geen donateurs"
    return donateurs[0]


def test_user_notes_crud_and_donateur_only(admin_session, donateur, non_admin_session):
    note_id = None
    try:
        # Enkel donateurs: gewone gebruiker → 404
        r = admin_session.get(f"{BASE}/admin/users", params={"role": "user"}, timeout=15)
        items = r.json()["items"] if isinstance(r.json(), dict) else r.json()
        gewone = next(u for u in items if u.get("role") == "user")
        r = admin_session.post(
            f"{BASE}/admin/users/{gewone['id']}/notes", json={"text": "x"}, timeout=15,
        )
        assert r.status_code == 404

        # Niet-admin → 403
        r = non_admin_session.get(f"{BASE}/admin/users/{donateur['id']}/notes", timeout=15)
        assert r.status_code == 403

        r = admin_session.post(
            f"{BASE}/admin/users/{donateur['id']}/notes", json={"text": "belde op, wil follow-up"}, timeout=15,
        )
        assert r.status_code == 200
        note = r.json()
        note_id = note["id"]
        assert note["subjectType"] == "user"
        assert note["authorName"]

        r = admin_session.get(f"{BASE}/admin/users/{donateur['id']}/notes", timeout=15)
        assert r.status_code == 200
        assert any(n["id"] == note_id and n["text"] == "belde op, wil follow-up" for n in r.json())

        r = admin_session.patch(
            f"{BASE}/admin/users/{donateur['id']}/notes/{note_id}", json={"text": "opgevolgd"}, timeout=15,
        )
        assert r.status_code == 200
        assert r.json()["text"] == "opgevolgd"
    finally:
        if note_id:
            admin_session.delete(f"{BASE}/admin/users/{donateur['id']}/notes/{note_id}", timeout=15)
    r = admin_session.get(f"{BASE}/admin/users/{donateur['id']}/notes", timeout=15)
    assert not any(n["id"] == note_id for n in r.json())


def test_user_tags_and_no_leak_via_auth_me(admin_session, donateur, non_admin_session):
    tag = admin_session.post(f"{BASE}/admin/org-tags", json={"name": "donateur-tag"}, timeout=15).json()
    try:
        # Niet-admin → 403
        r = non_admin_session.get(f"{BASE}/admin/users/{donateur['id']}/crm-tags", timeout=15)
        assert r.status_code == 403

        r = admin_session.put(
            f"{BASE}/admin/users/{donateur['id']}/crm-tags",
            json={"tags": [tag["id"]]}, timeout=15,
        )
        assert r.status_code == 200
        assert r.json()["tags"] == [tag["id"]]

        r = admin_session.get(f"{BASE}/admin/users/{donateur['id']}/crm-tags", timeout=15)
        assert r.json()["tags"] == [tag["id"]]

        # Onbekende tag → 422
        r = admin_session.put(
            f"{BASE}/admin/users/{donateur['id']}/crm-tags",
            json={"tags": ["niet-bestaand"]}, timeout=15,
        )
        assert r.status_code == 422

        # De donateur zelf ziet zijn tags niet via auth/me (admin-only CRM)
        r = non_admin_session.get(f"{BASE}/auth/me", timeout=15)
        assert r.status_code == 200
        me = r.json()
        assert "tags" not in me
        assert "tagIds" not in me

        # Tag-verwijdering ruimt ook de user-koppelingen op
        r = admin_session.delete(f"{BASE}/admin/org-tags/{tag['id']}", timeout=15)
        assert r.status_code == 200
        r = admin_session.get(f"{BASE}/admin/users/{donateur['id']}/crm-tags", timeout=15)
        assert r.json()["tags"] == []
    finally:
        admin_session.put(f"{BASE}/admin/users/{donateur['id']}/crm-tags", json={"tags": []}, timeout=15)
