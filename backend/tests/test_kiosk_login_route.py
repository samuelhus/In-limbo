TEST_SECRET = "test-secret-with-at-least-32-bytes"


class FakeUsers:
    def __init__(self, user):
        self.user = user

    async def find_one(self, query):
        if query.get("email") != self.user["email"]:
            return None
        if "role" in query and query["role"] != self.user["role"]:
            return None
        return self.user


class FakeDB:
    def __init__(self, user):
        self.users = FakeUsers(user)


def test_kiosk_login_route(monkeypatch):
    monkeypatch.setenv("MONGO_URL", "mongodb://localhost:27017")
    monkeypatch.setenv("DB_NAME", "test")
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("KIOSK_MODE_PASSWORD", "correct")

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from slowapi.middleware import SlowAPIMiddleware

    import routes.auth as auth_routes
    from auth import hash_password
    from deps import limiter

    user = {
        "id": "kiosk-id",
        "email": "kiosk@inlimbo.brussels",
        "role": "kiosk",
        "status": "validated",
        "passwordHash": hash_password("correct"),
    }
    monkeypatch.setattr(auth_routes, "db", FakeDB(user))

    app = FastAPI()
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.include_router(auth_routes.router, prefix="/api")
    client = TestClient(app)

    assert client.post("/api/auth/kiosk-login", json={}).status_code == 422
    assert client.post("/api/auth/kiosk-login", json={"password": "wrong"}).status_code == 401

    response = client.post("/api/auth/kiosk-login", json={"password": "correct"})
    assert response.status_code == 200
    assert response.cookies["il_token"]

    assert client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "correct"},
    ).status_code == 403
