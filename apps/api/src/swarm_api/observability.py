"""Observability primitives: request IDs, Prometheus-style metrics, Sentry.

Kept small and dependency-light on purpose. The /metrics endpoint emits
plain Prometheus text format from in-process counters — no
prometheus_client dep — which is enough for a single-replica deployment.
If/when we run multiple replicas we'll move to a real client + scrape.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_ID_HEADER = "X-Request-ID"


class _Counters:
    """In-memory monotonic counters. Threadsafe enough for asyncio."""

    def __init__(self) -> None:
        self.requests_total: dict[str, int] = {}
        self.requests_errors_total: dict[str, int] = {}
        self.jobs_started_total = 0
        self.jobs_completed_total = 0
        self.jobs_failed_total = 0

    def record_request(self, method: str, path: str, status: int) -> None:
        key = f"{method} {path}"
        self.requests_total[key] = self.requests_total.get(key, 0) + 1
        if status >= 500:
            self.requests_errors_total[key] = (
                self.requests_errors_total.get(key, 0) + 1
            )

    def render_prometheus(self) -> str:
        lines: list[str] = []
        lines.append("# HELP swarm_requests_total HTTP requests handled.")
        lines.append("# TYPE swarm_requests_total counter")
        for key, val in sorted(self.requests_total.items()):
            method, path = key.split(" ", 1)
            lines.append(
                f'swarm_requests_total{{method="{method}",path="{path}"}} {val}'
            )
        lines.append("# HELP swarm_requests_errors_total 5xx responses.")
        lines.append("# TYPE swarm_requests_errors_total counter")
        for key, val in sorted(self.requests_errors_total.items()):
            method, path = key.split(" ", 1)
            lines.append(
                f'swarm_requests_errors_total{{method="{method}",path="{path}"}} {val}'
            )
        lines.append("# HELP swarm_jobs_started_total Jobs accepted by the API.")
        lines.append("# TYPE swarm_jobs_started_total counter")
        lines.append(f"swarm_jobs_started_total {self.jobs_started_total}")
        lines.append("# HELP swarm_jobs_completed_total Jobs finished successfully.")
        lines.append("# TYPE swarm_jobs_completed_total counter")
        lines.append(f"swarm_jobs_completed_total {self.jobs_completed_total}")
        lines.append("# HELP swarm_jobs_failed_total Jobs that ended in FAILED.")
        lines.append("# TYPE swarm_jobs_failed_total counter")
        lines.append(f"swarm_jobs_failed_total {self.jobs_failed_total}")
        return "\n".join(lines) + "\n"


counters = _Counters()


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Bind a request_id to structlog contextvars for the duration of a request.

    Reads `X-Request-ID` from the incoming request if present, otherwise
    generates one. Always sets it on the response so callers can correlate
    client-side errors with server logs.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")

        response.headers[REQUEST_ID_HEADER] = request_id
        counters.record_request(
            request.method, request.url.path, response.status_code
        )
        return response


def init_sentry(dsn: str, environment: str = "production") -> bool:
    """Initialize Sentry if a DSN is provided and the SDK is installed.

    Returns True if initialization happened, False otherwise. Failure to
    import sentry_sdk is non-fatal — the app runs without it.
    """
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=0.0,
        send_default_pii=False,
    )
    return True
