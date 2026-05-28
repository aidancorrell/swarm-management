from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from swarm_api.db import Base, JobRecord
from swarm_api.workspace_cleanup import prune_once


@pytest.fixture
async def session_factory() -> async_sessionmaker:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return async_sessionmaker(engine, expire_on_commit=False)


async def _insert_job(
    factory: async_sessionmaker, job_id: str, *, done: bool, age_hours: int
) -> None:
    when = datetime.now(UTC) - timedelta(hours=age_hours)
    async with factory() as session:
        session.add(
            JobRecord(
                id=job_id,
                plan_json="{}",
                spec="",
                job_json="{}",
                done=done,
                created_at=when,
                updated_at=when,
            )
        )
        await session.commit()


async def test_prune_removes_only_old_done_workspaces(
    tmp_path: Path, session_factory: async_sessionmaker
) -> None:
    # Three jobs on disk:
    # - old_done_a: done, 200h old → should be pruned
    # - new_done_b: done, 1h old → kept (under TTL)
    # - old_running_c: not done, 200h old → kept (orchestrator may resume it)
    for jid in ("old_done_a", "new_done_b", "old_running_c"):
        d = tmp_path / jid
        d.mkdir()
        (d / "out.txt").write_text("hello")

    await _insert_job(session_factory, "old_done_a", done=True, age_hours=200)
    await _insert_job(session_factory, "new_done_b", done=True, age_hours=1)
    await _insert_job(session_factory, "old_running_c", done=False, age_hours=200)

    removed = await prune_once(tmp_path, session_factory, ttl_hours=168)

    assert removed == 1
    assert not (tmp_path / "old_done_a").exists()
    assert (tmp_path / "new_done_b").exists()
    assert (tmp_path / "old_running_c").exists()


async def test_prune_disabled_when_ttl_is_zero(
    tmp_path: Path, session_factory: async_sessionmaker
) -> None:
    (tmp_path / "old_done").mkdir()
    await _insert_job(session_factory, "old_done", done=True, age_hours=99999)

    removed = await prune_once(tmp_path, session_factory, ttl_hours=0)

    assert removed == 0
    assert (tmp_path / "old_done").exists()


async def test_prune_ignores_unknown_directories(
    tmp_path: Path, session_factory: async_sessionmaker
) -> None:
    # A stray directory with no matching JobRecord — leave it alone.
    (tmp_path / "stray").mkdir()

    removed = await prune_once(tmp_path, session_factory, ttl_hours=1)

    assert removed == 0
    assert (tmp_path / "stray").exists()
