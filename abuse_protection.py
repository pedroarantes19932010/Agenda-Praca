"""Bounded, process-local request throttling for a single-worker deployment."""
from threading import Lock
from time import monotonic
from math import ceil

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimiter:
    def __init__(self, max_keys=10000, clock=monotonic):
        self.max_keys = max_keys
        self.clock = clock
        self.windows = {}
        self.lock = Lock()

    def allow(self, key, limit, seconds):
        """Return 0 when allowed, otherwise seconds until retry."""
        with self.lock:
            now = self.clock()
            count, deadline = self.windows.get(key, (0, now + seconds))
            if deadline <= now:
                count, deadline = 0, now + seconds
            if key not in self.windows and len(self.windows) >= self.max_keys:
                self.windows = {k: v for k, v in self.windows.items() if v[1] > now}
                if len(self.windows) >= self.max_keys:
                    return 60
            if count >= limit:
                return max(1, ceil(deadline - now))
            self.windows[key] = (count + 1, deadline)
            return 0


RULES = {
    "/api/login": ("login", 10, 60),
    "/api/register": ("register", 5, 600),
    "/api/supabase/session": ("external_login", 10, 60),
    "/api/suggestions": ("suggestion", 5, 60),
    "/api/comments": ("comment", 10, 60),
    "/api/posts": ("post", 5, 60),
}


class AbuseProtection(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.limiter = RateLimiter()

    async def dispatch(self, request, call_next):
        if request.method == "POST":
            path = request.url.path.rstrip("/")
            rule = RULES.get(path)
            if path.startswith("/api/activities/") and path.endswith("/interest"):
                rule = ("interest", 10, 60)
            if rule:
                name, limit, seconds = rule
                # Do not trust arbitrary forwarded headers here. Configure
                # trusted reverse proxies in Uvicorn for production.
                ip = request.client.host if request.client else "unknown"
                retry = self.limiter.allow((name, ip), limit, seconds)
                if retry:
                    return JSONResponse(
                        {"detail": "Muitas solicitações. Tente novamente mais tarde."},
                        status_code=429,
                        headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
                    )
        return await call_next(request)
