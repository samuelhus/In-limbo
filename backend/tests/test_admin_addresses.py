import os
import re
from copy import deepcopy
from types import SimpleNamespace

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "test_db")
os.environ.setdefault("JWT_SECRET", "test-secret")

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from auth import get_admin_user
from routes import addresses


def _matches(doc, query):
    if not query:
        return True
    if "$or" in query:
        return any(_matches(doc, clause) for clause in query["$or"])
    for field, condition in query.items():
        value = doc.get(field)
        if isinstance(condition, dict) and "$regex" in condition:
            flags = re.IGNORECASE if condition.get("$options") == "i" else 0
            if not re.search(condition["$regex"], str(value or ""), flags):
                return False
        elif value != condition:
            return False
    return True


class FakeCursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, field, direction):
        self.docs.sort(key=lambda doc: (doc.get(field) or "").casefold(), reverse=direction == -1)
        return self

    async def to_list(self, limit):
        return deepcopy(self.docs[:limit])


class FakeAddressCollection:
    def __init__(self):
        self.docs = []

    def find(self, query, projection=None):
        return FakeCursor([deepcopy(doc) for doc in self.docs if _matches(doc, query)])

    async def find_one(self, query):
        return deepcopy(next((doc for doc in self.docs if _matches(doc, query)), None))

    async def insert_one(self, doc):
        self.docs.append(deepcopy(doc))

    async def update_one(self, query, update):
        doc = next((doc for doc in self.docs if _matches(doc, query)), None)
        if doc:
            doc.update(deepcopy(update.get("$set", {})))

    async def delete_one(self, query):
        original_length = len(self.docs)
        self.docs = [doc for doc in self.docs if not _matches(doc, query)]
        return SimpleNamespace(deleted_count=original_length - len(self.docs))


def _make_client(monkeypatch, collection, admin_dependency=None):
    monkeypatch.setattr(addresses, "db", SimpleNamespace(admin_addresses=collection))
    app = FastAPI()
    app.include_router(addresses.router, prefix="/api")
    app.dependency_overrides[get_admin_user] = admin_dependency or (
        lambda: {"id": "admin-id", "role": "admin"}
    )
    return TestClient(app)


@pytest.fixture
def address_client(monkeypatch):
    collection = FakeAddressCollection()
    return _make_client(monkeypatch, collection), collection


def test_admin_address_crud_and_search(address_client):
    client, _ = address_client
    first_response = client.post("/api/admin/addresses", json={
        "name": "Zeta",
        "address": "Straat 1\n1000 Brussel",
        "attention": "Mevrouw Janssens",
        "abbreviation": "Z",
    })
    assert first_response.status_code == 200
    first = first_response.json()
    assert first["id"]
    assert first["createdAt"]
    assert first["attention"] == "Mevrouw Janssens"
    assert first["abbreviation"] == "Z"
    assert "updatedAt" not in first

    second_response = client.post("/api/admin/addresses", json={
        "name": "Alpha",
        "address": "Andere laan 2\n2000 Antwerpen",
    })
    assert second_response.status_code == 200
    second = second_response.json()
    assert second["attention"] == ""
    assert second["abbreviation"] == ""

    response = client.get("/api/admin/addresses")
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Alpha", "Zeta"]

    response = client.get("/api/admin/addresses", params={"q": "1000"})
    assert [item["id"] for item in response.json()] == [first["id"]]

    response = client.get("/api/admin/addresses", params={"q": "alpha"})
    assert [item["id"] for item in response.json()] == [second["id"]]

    response = client.get("/api/admin/addresses", params={"q": "["})
    assert response.status_code == 200
    assert response.json() == []

    response = client.patch(f"/api/admin/addresses/{first['id']}", json={
        "name": "Zeta aangepast",
        "address": "Nieuwe straat 3\n1080 Brussel",
        "attention": "Dhr. Peeters",
        "abbreviation": "ZA",
    })
    assert response.status_code == 200
    assert response.json()["name"] == "Zeta aangepast"
    assert response.json()["address"] == "Nieuwe straat 3\n1080 Brussel"
    assert response.json()["attention"] == "Dhr. Peeters"
    assert response.json()["abbreviation"] == "ZA"
    assert response.json()["updatedAt"]

    response = client.get("/api/admin/addresses", params={"q": "1080"})
    assert [item["id"] for item in response.json()] == [first["id"]]

    response = client.patch(f"/api/admin/addresses/{first['id']}", json={
        "attention": "",
        "abbreviation": "",
    })
    assert response.status_code == 200
    assert response.json()["attention"] == ""
    assert response.json()["abbreviation"] == ""

    assert client.delete(f"/api/admin/addresses/{second['id']}").status_code == 200
    assert client.delete(f"/api/admin/addresses/{second['id']}").status_code == 404
    response = client.get("/api/admin/addresses")
    assert [item["id"] for item in response.json()] == [first["id"]]


def test_admin_address_legacy_doc_defaults_to_empty_metadata(address_client):
    client, collection = address_client
    collection.docs.append({
        "id": "legacy-id",
        "name": "Bestaand adres",
        "address": "Oude straat 1\n1000 Brussel",
        "createdAt": "2026-01-01T00:00:00+00:00",
    })

    response = client.get("/api/admin/addresses")

    assert response.status_code == 200
    assert response.json()[0]["attention"] == ""
    assert response.json()[0]["abbreviation"] == ""


def test_admin_address_validation_and_not_found(address_client):
    client, _ = address_client
    assert client.post("/api/admin/addresses", json={"name": " ", "address": "Adres"}).status_code == 422
    assert client.post("/api/admin/addresses", json={"name": "Naam", "address": ""}).status_code == 422
    assert client.post("/api/admin/addresses", json={
        "name": "Naam", "address": "Adres", "attention": "x" * 201,
    }).status_code == 422
    assert client.post("/api/admin/addresses", json={
        "name": "Naam", "address": "Adres", "abbreviation": "x" * 51,
    }).status_code == 422
    assert client.patch("/api/admin/addresses/onbekend", json={"name": "Naam"}).status_code == 404
    assert client.delete("/api/admin/addresses/onbekend").status_code == 404


def test_admin_address_routes_require_admin(monkeypatch):
    def deny_admin():
        raise HTTPException(status_code=403, detail="Verboden")

    client = _make_client(monkeypatch, FakeAddressCollection(), deny_admin)
    requests = [
        ("get", "/api/admin/addresses", None),
        ("post", "/api/admin/addresses", {"name": "Naam", "address": "Adres"}),
        ("patch", "/api/admin/addresses/adres-id", {"name": "Naam"}),
        ("delete", "/api/admin/addresses/adres-id", None),
    ]
    for method, path, body in requests:
        response = getattr(client, method)(path, json=body) if body is not None else getattr(client, method)(path)
        assert response.status_code == 403
