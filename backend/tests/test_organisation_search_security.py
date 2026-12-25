"""Security tests voor organisation zoekroutes — issue #117.

Test dat:
1. /organisations/check-similar geen pending/rejected orgs lekt
2. Regex-injectie wordt geneutraliseerd door re.escape()
"""
import os

# Zet env vars VOORDAT routes/deps worden geimporteerd
os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "test_db")
os.environ.setdefault("JWT_SECRET", "test-secret")

import re

import pytest

from routes import organisations, admin
from deps import limiter

# Schakel rate limiter uit voor unit tests
limiter.enabled = False


class _Cursor:
    def __init__(self, docs):
        self._docs = docs

    def sort(self, *args, **kwargs):
        return self

    def limit(self, n):
        return self

    async def to_list(self, n):
        return self._docs[:n]

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class _OrganisationsCollection:
    def __init__(self, docs):
        self._docs = docs
        self.last_query = None

    def find(self, query, projection=None):
        self.last_query = query
        # Simuleer Mongo filter op status
        status_filter = query.get("status", {})
        if isinstance(status_filter, dict) and "$in" in status_filter:
            allowed = status_filter["$in"]
            filtered = [d for d in self._docs if d.get("status") in allowed]
        else:
            filtered = self._docs
        return _Cursor(filtered)


class _DB:
    def __init__(self, orgs):
        self.organisations = _OrganisationsCollection(orgs)


def _org(oid, name, status):
    return {"id": oid, "name": name, "status": status}


class _Req:
    headers = {}
    client = type("C", (), {"host": "127.0.0.1"})()


@pytest.mark.asyncio
async def test_check_similar_excludes_pending_and_rejected(monkeypatch):
    """check-similar mag geen pending/rejected organisations teruggeven."""
    orgs = [
        _org("org1", "Actieve Org", "active"),
        _org("org2", "Inactieve Org", "inactive"),
        _org("org3", "Pending Org", "pending"),
        _org("org4", "Rejected Org", "rejected"),
    ]
    db = _DB(orgs)
    monkeypatch.setattr(organisations, "db", db)

    result = await organisations.check_similar_organisations(_Req(), name="Org")

    # Verifieer dat de query gefilterd is op status
    assert db.organisations.last_query is not None
    status_q = db.organisations.last_query.get("status", {})
    assert "$in" in status_q
    assert "pending" not in status_q["$in"]
    assert "rejected" not in status_q["$in"]

    # Verifieer dat alleen active/inactive in de matches zitten
    match_names = [m["name"] for m in result["matches"]]
    assert "Pending Org" not in match_names
    assert "Rejected Org" not in match_names


@pytest.mark.asyncio
async def test_list_organisations_escapes_regex(monkeypatch):
    """list_organisations moet re.escape() gebruiken voor de q parameter."""
    orgs = [_org("org1", "Test (Org)", "active")]
    db = _DB(orgs)
    monkeypatch.setattr(organisations, "db", db)

    # Query met regex special characters
    await organisations.list_organisations(_Req(), q="Test (Org")

    # Verifieer dat de query re.escape() gebruikt
    name_q = db.organisations.last_query.get("name", {})
    regex_pattern = name_q.get("$regex", "")
    # re.escape("Test (Org") escaped de ( karakter
    assert regex_pattern != "Test (Org"
    assert "\\(" in regex_pattern


@pytest.mark.asyncio
async def test_search_organisations_escapes_regex(monkeypatch):
    """search_organisations moet re.escape() gebruiken voor de q parameter."""
    orgs = [_org("org1", "Test*Org", "active")]
    db = _DB(orgs)
    monkeypatch.setattr(organisations, "db", db)

    # Query met regex special characters
    await organisations.search_organisations(_Req(), q="Test*Org")

    # Verifieer dat de query re.escape() gebruikt
    name_q = db.organisations.last_query.get("name", {})
    regex_pattern = name_q.get("$regex", "")
    # re.escape("Test*Org") escaped de * karakter
    assert regex_pattern != "Test*Org"
    assert "\\*" in regex_pattern


def test_org_filter_escapes_regex():
    """_org_filter in admin.py moet re.escape() gebruiken."""
    filt = admin._org_filter(q="Test[Org", category=None, status=None)
    name_q = filt.get("name", {})
    regex_pattern = name_q.get("$regex", "")
    # re.escape("Test[Org") escaped de [ karakter
    assert regex_pattern != "Test[Org"
    assert "\\[" in regex_pattern
