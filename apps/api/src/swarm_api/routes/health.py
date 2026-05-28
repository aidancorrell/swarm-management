"""Liveness / readiness / metrics endpoints."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from ..observability import counters

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics() -> str:
    """Prometheus text-format metrics. In-process counters; suitable for
    single-replica scraping. Move to a real client when we shard."""
    return counters.render_prometheus()
