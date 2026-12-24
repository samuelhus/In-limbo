TEST_SECRET = "test-secret-with-at-least-32-bytes"


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = documents or []
        self.inserted = []
        self.updates = []
        self.find_calls = []

    async def find_one(self, query, projection=None):
        self.find_calls.append(query)
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                return dict(document)
        return None

    async def insert_one(self, document):
        self.inserted.append(document)
        self.documents.append(dict(document))

    async def update_one(self, query, update):
        self.updates.append((query, update))
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                document.update(update.get("$set", {}))


class FakeDB:
    def __init__(self):
        self.organisations = FakeCollection([
            {"id": "org-1", "name": "Test organisatie", "status": "inactive"},
        ])
        self.checkouts = FakeCollection()
        self.users = FakeCollection()


def test_checkout_honeypot_skips_writes_and_normal_checkout_still_works(monkeypatch):
    monkeypatch.setenv("MONGO_URL", "mongodb://localhost:27017")
    monkeypatch.setenv("DB_NAME", "test")
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from slowapi.middleware import SlowAPIMiddleware

    import routes.checkout as checkout_routes
    from deps import limiter

    fake_db = FakeDB()
    monkeypatch.setattr(checkout_routes, "db", fake_db)

    app = FastAPI()
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.include_router(checkout_routes.router, prefix="/api")
    client = TestClient(app)

    payload = {
        "organisationId": "org-1",
        "items": [{"material": "Hout", "weightKg": 1.25}],
    }
    response = client.post("/api/checkout", json={**payload, "website": "http://spam.example"})

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert fake_db.organisations.find_calls == []
    assert fake_db.checkouts.inserted == []
    assert fake_db.organisations.updates == []
    assert fake_db.organisations.documents[0]["status"] == "inactive"

    response = client.post("/api/checkout", json={**payload, "website": ""})

    assert response.status_code == 200
    assert response.json() == {"ok": True, "totalWeightKg": 1.25}
    assert len(fake_db.checkouts.inserted) == 1
    assert fake_db.checkouts.inserted[0]["organisationId"] == "org-1"
    assert len(fake_db.organisations.updates) == 1
    assert fake_db.organisations.documents[0]["status"] == "active"
