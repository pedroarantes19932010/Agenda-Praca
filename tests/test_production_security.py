import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from production_security import production_mode, SecurityHeaders

VALID = "postgresql+psycopg://agenda_app:example@localhost/db?sslmode=verify-full"


@pytest.mark.parametrize("env", ["development", "test"])
def test_local_mode(env):
    assert not production_mode(env, "sqlite:///local.db", "0")


def test_production_mode():
    assert production_mode("production", VALID, "1")


@pytest.mark.parametrize("url,cookie", [
    ("sqlite:///local.db", "1"),
    (VALID.replace("verify-full", "require"), "1"),
    (VALID.replace("agenda_app", "postgres.project"), "1"),
    (VALID, "0"),
])
def test_reject_insecure_config(url, cookie):
    with pytest.raises(RuntimeError):
        production_mode("production", url, cookie)


def test_reject_unknown_environment():
    with pytest.raises(RuntimeError):
        production_mode("prod", VALID, "1")


@pytest.mark.parametrize("production", [False, True])
def test_headers(production):
    app = FastAPI()
    app.add_middleware(SecurityHeaders, production=production)

    @app.get("/api/test")
    def sample():
        return {"ok": True}

    with TestClient(app) as client:
        response = client.get("/api/test")
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Cache-Control"] == "no-store"
        assert ("Strict-Transport-Security" in response.headers) == production
        assert "Cache-Control" not in client.get("/docs").headers
