"""Request-scope middleware: body-size limit + optional API-key check."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .config import get_settings

_CallNext = Callable[[Request], Awaitable[Response]]

_BODY_LIMIT_EXEMPT: frozenset[str] = frozenset(
    {"/health", "/ready", "/metrics", "/github/webhook"}
)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Refuse requests whose declared Content-Length exceeds the
    configured cap. Cheaper than letting the body fill memory before
    pydantic / FastAPI rejects it. Set `MAX_REQUEST_BODY_BYTES=0` to
    disable; webhook + health endpoints are exempt either way."""

    async def dispatch(self, request: Request, call_next: _CallNext) -> Response:
        settings = get_settings()
        cap = settings.max_request_body_bytes
        if cap and request.url.path not in _BODY_LIMIT_EXEMPT:
            raw_len = request.headers.get("content-length")
            if raw_len is not None:
                try:
                    declared = int(raw_len)
                except ValueError:
                    return JSONResponse(
                        {"detail": "invalid Content-Length header"},
                        status_code=400,
                    )
                if declared > cap:
                    return JSONResponse(
                        {
                            "detail": (
                                f"request body exceeds {cap} bytes "
                                f"(got {declared}); raise "
                                "MAX_REQUEST_BODY_BYTES if this is intentional"
                            )
                        },
                        status_code=413,
                    )
        return await call_next(request)

_EXEMPT_PATHS = {
    "/health",
    "/ready",
    "/metrics",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/github/webhook",
    "/github/app",
}


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: _CallNext) -> Response:
        settings = get_settings()
        if not settings.api_key:
            return await call_next(request)

        # Exempt preflight and public paths.
        if request.method == "OPTIONS" or request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        key = request.headers.get("X-API-Key") or _bearer(request)
        if key != settings.api_key:
            return JSONResponse({"detail": "Invalid or missing API key"}, status_code=401)

        return await call_next(request)


def _bearer(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None
