from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from pilot_access import PilotAccess, validate_pilot_password

PASSWORD = "test-pilot-password-123456789"


def test_pilot_configuration():
    assert validate_pilot_password(False, "") == ""
    assert validate_pilot_password(True, PASSWORD) == PASSWORD
    for invalid in ("", "short", "a" * 129, "a" * 30 + ":"):
        with pytest.raises(RuntimeError):
            validate_pilot_password(True, invalid)


def test_gate_blocks_site_and_api():
    app = FastAPI()
    app.add_middleware(PilotAccess, password=PASSWORD)

    @app.get("/")
    @app.get("/api/activities")
    @app.get("/healthz")
    def read():
        return {"ok": True}

    @app.post("/healthz")
    def write():
        return {"ok": True}

    with TestClient(app) as client:
        for path in ("/", "/api/activities"):
            response = client.get(path)
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"].startswith("Basic ")
            assert response.headers["Cache-Control"] == "no-store"
            assert client.get(path, auth=("piloto", "wrong")).status_code == 401
            assert client.get(path, headers={"Authorization": "Basic !!!"}).status_code == 401
            response = client.get(path, auth=("piloto", PASSWORD))
            assert response.status_code == 200
            assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
        assert client.get("/healthz").status_code == 200
        assert client.post("/healthz").status_code == 401
