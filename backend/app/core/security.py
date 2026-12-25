"""Request limits and browser security headers for the whole app."""
from fastapi import FastAPI, Request

from app.auth.security import AttemptLimiter
from app.core.config import get_settings
from app.core.errors import _error

MAX_JSON_BYTES = 200_000
UPLOAD_PATH = "/api/v1/files"
# The API documentation page loads its scripts from a CDN, so it is left out of the policy.
DOCS_PATHS = ("/docs", "/redoc")
CSP = ("default-src 'self'; object-src 'none'; base-uri 'none'; "
       "frame-ancestors 'none'; form-action 'self'")

# Per client address, in memory (one server process).
api_requests = AttemptLimiter(limit=600, window=60)
registrations = AttemptLimiter(limit=20, window=3600)


def install_security(app: FastAPI) -> None:
    @app.middleware("http")
    async def limits_and_headers(request: Request, call_next):
        path, method = request.url.path, request.method
        client = request.client.host if request.client else "unknown"
        if path.startswith("/api/") and not path.startswith("/api/v1/health"):
            if not api_requests.try_acquire(client):
                return _error(request, 429, "too_many_requests", "Too many requests. Wait a minute.")
            if method == "POST" and path == "/api/v1/auth/register" and not registrations.try_acquire(client):
                return _error(request, 429, "too_many_requests", "Too many new accounts. Try later.")
        if method in ("POST", "PUT", "PATCH", "DELETE") and path != UPLOAD_PATH:
            length = request.headers.get("content-length", "0")
            if "transfer-encoding" in request.headers:
                return _error(request, 411, "length_required", "The request size is missing.")
            if not length.isdigit() or int(length) > MAX_JSON_BYTES:
                return _error(request, 413, "request_too_large", "The request is too large.")
        response = await call_next(request)
        if not path.startswith(DOCS_PATHS):
            response.headers["Content-Security-Policy"] = CSP
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if get_settings().cookie_secure:  # only meaningful over HTTPS
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response
