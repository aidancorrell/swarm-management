"""Background pruning of finished job workspaces.

Walks `jobs_dir` and removes per-job directories whose corresponding
JobRecord is done and older than the configured TTL. The DB row stays
intact (history is cheap to keep; output files are not). The download
endpoint already 404s gracefully when the workspace is missing.
"""

from __future__ import annotations

import asyncio
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from .db import JobRecord
from .logging import get_logger

_log = get_logger(__name__)


async def prune_once(
    jobs_dir: Path,
    session_factory: async_sessionmaker,
    ttl_hours: int,
) -> int:
    """Run one cleanup pass. Returns the number of directories removed."""
    if ttl_hours <= 0 or not jobs_dir.exists():
        return 0

    cutoff = datetime.now(UTC) - timedelta(hours=ttl_hours)

    async with session_factory() as session:
        result = await session.execute(
            select(JobRecord.id).where(
                JobRecord.done.is_(True),
                JobRecord.updated_at < cutoff,
            )
        )
        candidate_ids = {row[0] for row in result.all()}

    if not candidate_ids:
        return 0

    removed = 0
    for path in jobs_dir.iterdir():
        if not path.is_dir():
            continue
        if path.name not in candidate_ids:
            continue
        try:
            shutil.rmtree(path)
            removed += 1
            _log.info("workspace.cleanup.removed", job_id=path.name)
        except Exception as exc:
            _log.warning(
                "workspace.cleanup.error", job_id=path.name, error=str(exc)
            )

    return removed


async def run_periodic_cleanup(
    jobs_dir: Path,
    session_factory: async_sessionmaker,
    ttl_hours: int,
    interval_seconds: int,
    stop_event: asyncio.Event,
) -> None:
    """Long-lived cleanup loop. Exits cleanly when `stop_event` is set."""
    if ttl_hours <= 0:
        _log.info("workspace.cleanup.disabled")
        return

    _log.info(
        "workspace.cleanup.start",
        ttl_hours=ttl_hours,
        interval_seconds=interval_seconds,
    )
    while not stop_event.is_set():
        try:
            removed = await prune_once(jobs_dir, session_factory, ttl_hours)
            if removed:
                _log.info("workspace.cleanup.pass", removed=removed)
        except Exception as exc:
            # Don't let cleanup errors kill the loop — log and keep ticking.
            _log.exception("workspace.cleanup.pass.error", error=str(exc))

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except TimeoutError:
            continue
