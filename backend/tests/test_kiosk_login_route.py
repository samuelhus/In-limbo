TEST_SECRET = "test-secret-with-at-least-32-bytes"


class FakeUsers:
    def __init__(self, users):
        self.users = users

    async def find_one(self, query, projection=None):
        for user in self.users:
            if "id" in query and query["id"] != user["id"]:
                continue
            if "email" in query and query["email"] != user["email"]:
                continue
            if "role" in query and query["role"] != user["role"]:
                continue
            return dict(user)
        return None


class FakeSettings:
    def __init__(self):
        self.doc = None

    async def find_one(self, query, projection=None):
        if query.get("_id") == "kiosk_auth":
            return self.doc
        return None

    async def find_one_and_update(self, query, update, upsert=False, return_document=None):
        if self.doc is None:
            self.doc = {"_id": "kiosk_auth", "sessionVersion": 0}
        for key, value in update.get("$setOnInsert", {}).items():
            self.doc.setdefault(key, value)
        for key, value in update.get("$set", {}).items():
            self.doc[key] = value
        for key, value in update.get("$inc", {}).items():
            self.doc[key] = self.doc.get(key, 0) + value
        return self.doc


class FakeEvents:
    def __init__(self):
        self.items = []

    async def insert_one(self, doc):
        self.items.append(doc)


class FakeDB:
    def __init__(self, users):
        self.users = FakeUsers(users)
        self.kiosk_settings = FakeSettings()
        self.kiosk_password_events = FakeEvents()


def test_kiosk_login_route(monkeypatch):
    monkeypatch.setenv("MONGO_URL", "mongodb://localhost:27017")
    monkeypatch.setenv("DB_NAME", "test")
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("KIOSK_MODE_PASSWORD", "correct")

    import jwt
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from slowapi.middleware import SlowAPIMiddleware

    import routes.auth as auth_routes
    import routes.kiosk as kiosk_routes
    from auth import get_admin_user, hash_password, verify_password
    from deps import limiter

    user = {
        "id": "kiosk-id",
        "email": "kiosk@inlimbo.brussels",
        "role": "kiosk",
        "status": "validated",
        "passwordHash": hash_password("correct"),
    }
    admin_user = {
        "id": "admin-id",
        "email": "admin@example.com",
        "role": "admin",
        "status": "validated",
        "passwordHash": hash_password("admin-secret"),
    }
    fake_db = FakeDB([user, admin_user])
    monkeypatch.setattr(auth_routes, "db", fake_db)
    monkeypatch.setattr(kiosk_routes, "db", fake_db)

    app = FastAPI()
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(kiosk_routes.router, prefix="/api")
    app.dependency_overrides[get_admin_user] = lambda: {"id": "admin-id", "role": "admin"}
    client = TestClient(app)

    assert client.post("/api/auth/kiosk-login", json={}).status_code == 422
    assert client.post("/api/auth/kiosk-login", json={"password": "wrong"}).status_code == 401

    response = client.post("/api/auth/kiosk-login", json={"password": "correct"})
    assert response.status_code == 200
    assert response.cookies["il_token"]
    old_token = response.cookies["il_token"]

    assert client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "correct"},
    ).status_code == 403

    assert client.put(
        "/api/admin/kiosk/password",
        json={"currentPassword": "admin-secret", "password": "short"},
    ).status_code == 422
    assert client.put(
        "/api/admin/kiosk/password",
        json={"currentPassword": "wrong", "password": "new-password"},
    ).status_code == 403
    response = client.put(
        "/api/admin/kiosk/password",
        json={"currentPassword": "admin-secret", "password": "new-password"},
    )
    assert response.status_code == 200

    settings = fake_db.kiosk_settings.doc
    assert settings["sessionVersion"] == 1
    assert settings["passwordHash"] != "new-password"
    assert verify_password("new-password", settings["passwordHash"])
    assert len(fake_db.kiosk_password_events.items) == 1

    assert client.post("/api/auth/kiosk-login", json={"password": "correct"}).status_code == 401
    response = client.post("/api/auth/kiosk-login", json={"password": "new-password"})
    assert response.status_code == 200
    payload = jwt.decode(response.cookies["il_token"], TEST_SECRET, algorithms=["HS256"])
    assert payload["kvs"] == 1

    import asyncio
    import sys
    from types import ModuleType, SimpleNamespace

    from auth import get_current_user_optional

    fake_server = ModuleType("server")
    fake_server.db = fake_db
    monkeypatch.setitem(sys.modules, "server", fake_server)

    old_request = SimpleNamespace(cookies={"il_token": old_token}, headers={})
    new_request = SimpleNamespace(cookies={"il_token": response.cookies["il_token"]}, headers={})
    assert asyncio.run(get_current_user_optional(old_request)) is None
    assert asyncio.run(get_current_user_optional(new_request))["id"] == "kiosk-id"
