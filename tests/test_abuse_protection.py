from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from abuse_protection import AbuseProtection, RateLimiter, RULES


def test_window_expiry_and_ip_isolation():
    now = [0]
    limiter = RateLimiter(clock=lambda: now[0])
    assert limiter.allow(("login", "a"), 2, 60) == 0
    assert limiter.allow(("login", "a"), 2, 60) == 0
    assert limiter.allow(("login", "a"), 2, 60) == 60
    assert limiter.allow(("login", "b"), 2, 60) == 0
    now[0] = 60
    assert limiter.allow(("login", "a"), 2, 60) == 0


def test_memory_bound_and_expiry():
    now = [0]
    limiter = RateLimiter(max_keys=2, clock=lambda: now[0])
    assert limiter.allow("a", 1, 10) == 0
    assert limiter.allow("b", 1, 10) == 0
    assert limiter.allow("c", 1, 10) > 0
    assert len(limiter.windows) == 2
    now[0] = 11
    assert limiter.allow("c", 1, 10) == 0
    assert len(limiter.windows) == 1


@pytest.mark.parametrize("path,limit", [
    *[(path, rule[1]) for path, rule in RULES.items()],
    ("/api/activities/1/interest", 10),
])
def test_http_rate_limit(path, limit):
    app = FastAPI()
    app.add_middleware(AbuseProtection)

    @app.post(path)
    def submit():
        return {"ok": True}

    @app.get(path)
    def read():
        return {"ok": True}

    with TestClient(app) as client:
        for _ in range(limit):
            assert client.post(path).status_code == 200
        result = client.post(path)
        assert result.status_code == 429
        assert int(result.headers["Retry-After"]) > 0
        assert client.get(path).status_code == 200


def test_interest_limit_shared_across_activities():
    app = FastAPI()
    app.add_middleware(AbuseProtection)

    @app.post("/api/activities/{aid}/interest")
    def submit(aid: int):
        return {"ok": True}

    with TestClient(app) as client:
        for i in range(10):
            assert client.post(f"/api/activities/{i}/interest").status_code == 200
        assert client.post("/api/activities/99/interest").status_code == 429
