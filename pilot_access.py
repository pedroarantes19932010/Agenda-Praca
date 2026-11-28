"""Temporary access gate for a restricted HTTPS pilot; not resident authentication."""
import base64
import binascii
import re
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


def validate_pilot_password(production, password):
    if production and not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", password):
        raise RuntimeError("Production pilot requires PILOT_ACCESS_PASSWORD (24-128 URL-safe characters)")
    return password if production else ""


class PilotAccess(BaseHTTPMiddleware):
    def __init__(self, app, password):
        super().__init__(app)
        self.expected = ("piloto:" + password).encode("ascii")

    async def dispatch(self, request, call_next):
        if request.method == "GET" and request.url.path == "/healthz":
            return await call_next(request)
        value = request.headers.get("authorization", "")
        scheme, _, encoded = value.partition(" ")
        valid = False
        if scheme.lower() == "basic" and 0 < len(encoded) <= 512:
            try:
                decoded = base64.b64decode(encoded, validate=True)
                valid = secrets.compare_digest(decoded, self.expected)
            except (ValueError, binascii.Error):
                pass
        if not valid:
            return JSONResponse(
                {"detail": "Piloto restrito. Acesso autorizado necessário."},
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Agenda da Praca - piloto", charset="UTF-8"',
                         "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"},
            )
        response = await call_next(request)
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Cache-Control"] = "no-store"
        return response
