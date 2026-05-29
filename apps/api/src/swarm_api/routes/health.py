"""Liveness / readiness / metrics endpoints.

The split between `/health` and `/ready` is the standard
Kubernetes-style separation:

- `/health` is **liveness** — the process is up and serving HTTP. If
  this is failing, restart the container. It does no I/O so it can't
  cascade-fail when an upstream is sick.
- `/ready` is **readiness** — every dependency the API needs to serve
  real traffic is reachable. Used by load balancers to decide whether
  to route a request. Can flap on DB blips; that's the point.

Docker compose healthchecks point at `/health` for the same reason —
we don't want compose marking the api unhealthy because Postgres took
a couple of seconds to wake up.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import text

from ..logging import get_logger
from ..observability import counters

router = APIRouter(tags=["health"])
log = get_logger(__name__)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> JSONResponse:
    """Probe every backing service. Returns 200 only when all are
    reachable; 503 otherwise. Body always includes a per-component
    status map so operators can see which dependency is sick."""
    components: dict[str, str] = {}
    overall_ok = True

    # Database: cheap `SELECT 1` against the configured connection.
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        components["database"] = "not_initialized"
        overall_ok = False
    else:
        try:
            async with factory() as session:
                await session.execute(text("SELECT 1"))
            components["database"] = "ok"
        except Exception as exc:
            log.warning("ready.db.unreachable", error=str(exc))
            components["database"] = f"error: {type(exc).__name__}"
            overall_ok = False

    return JSONResponse(
        status_code=200 if overall_ok else 503,
        content={"status": "ok" if overall_ok else "degraded", "components": components},
    )


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics() -> str:
    """Prometheus text-format metrics. In-process counters; suitable for
    single-replica scraping. Move to a real client when we shard."""
    return counters.render_prometheus()
