import asyncio

from models import OrgUpdate
from routes import organisations


class _Organisations:
    def __init__(self, doc):
        self.doc = doc

    async def find_one(self, query, projection=None):
        clauses = query.get("$or", [query])
        for clause in clauses:
            if all(self.doc.get(key) == value for key, value in clause.items()):
                return dict(self.doc)
        return None

    async def update_one(self, query, update):
        self.doc.update(update["$set"])


class _DB:
    def __init__(self, doc):
        self.organisations = _Organisations(doc)


def _doc():
    return {
        "id": "org1",
        "slug": "test-org",
        "name": "Test Org",
        "description": "Oude beschrijving",
        "status": "active",
        "category": "ander",
        "categories": ["ander"],
    }


def _user():
    return {"organisationId": "org1", "role": "user"}


def test_update_returns_updated_organisation(monkeypatch):
    async def run():
        db = _DB(_doc())
        monkeypatch.setattr(organisations, "db", db)

        result = await organisations.update_organisation(
            "org1", OrgUpdate(description="Nieuwe beschrijving"), _user()
        )

        assert result["description"] == "Nieuwe beschrijving"
        assert db.organisations.doc["description"] == "Nieuwe beschrijving"

    asyncio.run(run())


def test_empty_update_returns_organisation(monkeypatch):
    async def run():
        db = _DB(_doc())
        monkeypatch.setattr(organisations, "db", db)

        result = await organisations.update_organisation("org1", OrgUpdate(), _user())

        assert result["id"] == "org1"
        assert result["name"] == "Test Org"

    asyncio.run(run())
