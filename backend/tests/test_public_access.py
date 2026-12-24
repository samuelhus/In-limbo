"""Toegangsregels voor het beveiligde kiosk-account en de publieke organisatielijst."""
import os

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"
KIOSK_MODE_PASSWORD = os.environ.get("KIOSK_MODE_PASSWORD")


@pytest.fixture(scope="module")
def kiosk():
    if not KIOSK_MODE_PASSWORD:
        pytest.skip("KIOSK_MODE_PASSWORD is niet geconfigureerd")
    s = requests.Session()
    r = s.post(f"{API}/auth/kiosk-login", json={"password": KIOSK_MODE_PASSWORD}, timeout=20)
    assert r.status_code == 200, r.text
    # De cookie is Secure; via de header werkt de test ook over http://localhost.
    s.headers["Authorization"] = f"Bearer {r.cookies['il_token']}"
    return s


def test_kiosk_login_zonder_wachtwoord_wordt_geweigerd():
    r = requests.post(f"{API}/auth/kiosk-login", json={}, timeout=20)
    assert r.status_code == 422


def test_kiosk_login_met_fout_wachtwoord_wordt_geweigerd():
    if not KIOSK_MODE_PASSWORD:
        pytest.skip("KIOSK_MODE_PASSWORD is niet geconfigureerd")
    r = requests.post(f"{API}/auth/kiosk-login", json={"password": "fout-wachtwoord"}, timeout=20)
    assert r.status_code == 401


def test_kiosk_kan_lezen(kiosk):
    assert kiosk.get(f"{API}/auth/me", timeout=20).status_code == 200
    listings = kiosk.get(f"{API}/listings", timeout=20)
    assert listings.status_code == 200
    assert all(item.get("limited") is True for item in listings.json()["items"])


@pytest.mark.parametrize("method,path,body", [
    ("patch", "/users/me", {"password": "nieuwwachtwoord"}),
    ("patch", "/users/me", {"email": "iemand@example.com"}),
    ("delete", "/users/me", None),
    ("patch", "/users/me/email-preferences", {}),
    ("get", "/cloudinary/signature", None),
    ("get", "/cloudinary/pdf-signature", None),
])
def test_kiosk_kan_niets_wijzigen_of_uploaden(kiosk, method, path, body):
    r = kiosk.request(method, f"{API}{path}", json=body, timeout=20)
    assert r.status_code == 403, r.text


def test_organisatielijst_toont_enkel_zichtbare_partners():
    r = requests.get(f"{API}/organisations", params={"validated_only": "false"}, timeout=20)
    assert r.status_code == 200
    for org in r.json():
        assert org["status"] in ("active", "inactive")
        assert org.get("visibleOnPartnerPage") is not False
        assert "rejectionReason" not in org
