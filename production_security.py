"""Production configuration checks and baseline HTTP security headers."""
from sqlalchemy.engine import make_url
from starlette.middleware.base import BaseHTTPMiddleware


def production_mode(environment, database_url, cookie_secure):
    environment = environment.strip().lower()
    if environment not in {"development", "production", "test"}:
        raise RuntimeError("APP_ENV must be development, test or production")
    if environment != "production":
        return False
    url = make_url(database_url)
    if url.get_backend_name() != "postgresql":
        raise RuntimeError("Production requires PostgreSQL")
    if url.query.get("sslmode") != "verify-full":
        raise RuntimeError("Production requires PostgreSQL sslmode=verify-full")
    if not url.username or url.username.split(".")[0] == "postgres":
        raise RuntimeError("Production requires a dedicated database user")
    if cookie_secure != "1":
        raise RuntimeError("Production requires COOKIE_SECURE=1")
    return True


class SecurityHeaders(BaseHTTPMiddleware):
    def __init__(self, app, production=False):
        super().__init__(app)
        self.production = production

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        if self.production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response
