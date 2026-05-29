"""Concurrency semantics for the synchronous job store.

Earlier versions used fire-and-forget background writes. Phase A2
switched to awaited writes so a successful return means durable. This
module documents what happens under concurrent push/finish patterns —
useful as both a regression test and a spec for callers.

The orchestrator drives push/finish serially per job, so true
concurrent writes shouldn't happen in production. These tests exist
to ensure that if they DID happen (e.g. retry semantics evolve), the
state stays consistent.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from swarm_api import store as _store
from swarm_api.db import Base, JobRecord, ensure_solo_tenancy
from swarm_core.runs import JobRun, JobStatus


@pytest.fixture
def store_with_engine(tmp_path) -> Iterator[async_sessionmaker]:
    """Bind the module-level store to a fresh per-test file SQLite so
    concurrent writes go through the same connection pool the real API
    uses (not in-memory, which has serialised semantics)."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'concurrency.db'}"

    async def setup():
        engine = create_async_engine(db_url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        await ensure_solo_tenancy(factory)
        return engine, factory

    engine, factory = asyncio.new_event_loop().run_until_complete(setup())
    _store.clear()
    _store.init_store(engine, factory)
    try:
        yield factory
    finally:
        _store.clear()
        # Note: we don't dispose engine here because the test loop is
        # already torn down. SQLAlchemy reclaims on GC.


def _new_job(job_id: str = "j1", status: JobStatus = JobStatus.PENDING) -> JobRun:
    return JobRun(
        job_id=job_id,
        plan_id="p",
        status=status,
        started_at=datetime.now(UTC),
        workspace="/tmp/test",
        tasks={},
    )


async def _read_record(factory: async_sessionmaker, job_id: str) -> JobRecord | None:
    async with factory() as session:
        result = await session.execute(select(JobRecord).where(JobRecord.id == job_id))
        return result.scalars().first()


async def test_sequential_push_then_finish_lands_done_true(
    store_with_engine,
) -> None:
    """Baseline: push() then finish() → JobRecord.done is True."""
    factory = store_with_engine
    entry = _store.create_entry(_new_job(), workspace_id="solo-default")
    await entry.push(_new_job(status=JobStatus.RUNNING))
    await entry.finish(_new_job(status=JobStatus.COMPLETED))

    rec = await _read_record(factory, "j1")
    assert rec is not None
    assert rec.done is True


async def test_concurrent_push_finish_does_not_corrupt_row(
    store_with_engine,
) -> None:
    """asyncio.gather(push, finish) — neither call should raise and the
    final row must be readable. We don't pin which snapshot wins;
    we're verifying that concurrent merge() calls don't deadlock
    or leave the row partially written."""
    factory = store_with_engine
    entry = _store.create_entry(_new_job(), workspace_id="solo-default")

    push_snapshot = _new_job(status=JobStatus.RUNNING)
    finish_snapshot = _new_job(status=JobStatus.COMPLETED)

    # gather raises if either coroutine raises; we want both to complete.
    results = await asyncio.gather(
        entry.push(push_snapshot),
        entry.finish(finish_snapshot),
        return_exceptions=True,
    )
    for r in results:
        assert not isinstance(r, Exception), r

    rec = await _read_record(factory, "j1")
    assert rec is not None
    # The job_json reflects whichever snapshot committed last; both
    # are valid serialisations of a JobRun for the same id.
    assert "j1" in rec.job_json


async def test_repeated_push_keeps_in_memory_consistent(
    store_with_engine,
) -> None:
    """Multiple sequential pushes update the in-memory entry and the DB
    row in lockstep — the JobEntry's `job` field always matches the
    last-pushed snapshot."""
    factory = store_with_engine
    entry = _store.create_entry(_new_job(), workspace_id="solo-default")

    for i in range(5):
        snap = _new_job(status=JobStatus.RUNNING)
        snap.error = f"iteration {i}"
        await entry.push(snap)
        assert entry.job.error == f"iteration {i}"

    rec = await _read_record(factory, "j1")
    assert rec is not None
    assert "iteration 4" in rec.job_json


async def test_finish_persists_done_flag_for_status(
    store_with_engine,
) -> None:
    """Both COMPLETED and FAILED terminal states flip JobRecord.done
    to True. The counter side-effects on `observability.counters` are
    also exercised here."""
    factory = store_with_engine
    from swarm_api.observability import counters

    before_completed = counters.jobs_completed_total
    before_failed = counters.jobs_failed_total

    e1 = _store.create_entry(_new_job("done-ok"), workspace_id="solo-default")
    await e1.finish(_new_job("done-ok", status=JobStatus.COMPLETED))

    e2 = _store.create_entry(_new_job("done-bad"), workspace_id="solo-default")
    await e2.finish(_new_job("done-bad", status=JobStatus.FAILED))

    assert counters.jobs_completed_total == before_completed + 1
    assert counters.jobs_failed_total == before_failed + 1

    for jid in ("done-ok", "done-bad"):
        rec = await _read_record(factory, jid)
        assert rec is not None
        assert rec.done is True
