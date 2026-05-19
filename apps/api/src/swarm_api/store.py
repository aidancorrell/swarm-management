"""Job store: in-memory write-through cache backed by Postgres.

The events list stays in memory (SSE data is transient). DB writes are
fire-and-forget background tasks so the hot SSE path stays non-blocking.

Phase 2 adds Postgres persistence so jobs survive API restarts.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from swarm_core.plans import Plan
from swarm_core.runs import JobRun

from .db import JobRecord

# Keep task references alive to avoid GC cancellation (RUF006).
_bg_tasks: set[asyncio.Task] = set()

# Module-level singletons — reset between tests via init_store / clear.
_jobs: dict[str, JobEntry] = {}
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker | None = None


@dataclass
class JobEntry:
    job: JobRun
    plan: Plan | None = None
    spec: str = ""
    # Serialised JobRun snapshots in arrival order (transient, not persisted).
    events: list[str] = field(default_factory=list)
    done: bool = False

    def push(self, snapshot: JobRun) -> None:
        self.job = snapshot
        self.events.append(snapshot.model_dump_json())
        _schedule_persist(self, done=False)

    def finish(self, final: JobRun) -> None:
        self.job = final
        self.done = True
        _schedule_persist(self, done=True)


def _schedule_persist(entry: JobEntry, *, done: bool) -> None:
    """Fire-and-forget DB write. No-ops if no session factory is configured."""
    if _session_factory is None:
        return
    task = asyncio.create_task(_persist(entry, done=done))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


async def _persist(entry: JobEntry, *, done: bool) -> None:
    assert _session_factory is not None
    now = datetime.now(UTC)
    plan_json = entry.plan.model_dump_json() if entry.plan is not None else "{}"
    job_json = entry.job.model_dump_json()
    job_id = entry.job.job_id

    async with _session_factory() as session:
        # Use merge (upsert) to avoid UNIQUE conflicts from concurrent persist tasks.
        record = JobRecord(
            id=job_id,
            plan_json=plan_json,
            spec=entry.spec,
            job_json=job_json,
            done=done,
            created_at=now,
            updated_at=now,
        )
        await session.merge(record)
        await session.commit()


def init_store(engine: AsyncEngine, session_factory: async_sessionmaker) -> None:
    global _engine, _session_factory
    _engine = engine
    _session_factory = session_factory


def create_entry(job: JobRun, *, plan: Plan | None = None, spec: str = "") -> JobEntry:
    entry = JobEntry(job=job, plan=plan, spec=spec)
    _jobs[job.job_id] = entry
    return entry


def get_entry(job_id: str) -> JobEntry | None:
    return _jobs.get(job_id)


async def get_entry_async(job_id: str) -> JobEntry | None:
    """Async variant that falls back to the DB if not in cache."""
    entry = _jobs.get(job_id)
    if entry is not None:
        return entry
    if _session_factory is None:
        return None
    async with _session_factory() as session:
        record = await session.get(JobRecord, job_id)
        if record is None:
            return None
        return _hydrate(record)


async def list_entries() -> list[JobEntry]:
    """Return all job entries.

    Always includes in-memory entries (fire-and-forget writes may not have
    committed yet). Supplements with any DB-only records (jobs from prior
    runs that were not loaded at startup).
    """
    if _session_factory is None:
        return list(_jobs.values())

    # Start from the live in-memory cache — always authoritative.
    merged: dict[str, JobEntry] = dict(_jobs)

    # Pull DB records that are not already in cache (from prior restarts).
    async with _session_factory() as session:
        result = await session.execute(
            select(JobRecord).order_by(JobRecord.created_at.desc())
        )
        records = result.scalars().all()
    for record in records:
        if record.id not in merged:
            hydrated = _hydrate(record)
            _jobs[record.id] = hydrated
            merged[record.id] = hydrated

    return list(merged.values())


def _hydrate(record: JobRecord) -> JobEntry:
    job = JobRun.model_validate_json(record.job_json)
    plan: Plan | None = None
    if record.plan_json and record.plan_json != "{}":
        try:
            plan = Plan.model_validate_json(record.plan_json)
        except Exception:
            plan = None
    return JobEntry(job=job, plan=plan, spec=record.spec, done=record.done)


async def load_incomplete_jobs() -> list[JobEntry]:
    """Return all jobs with done=False from the DB."""
    if _session_factory is None:
        return []
    async with _session_factory() as session:
        result = await session.execute(
            select(JobRecord).where(JobRecord.done == False)  # noqa: E712
        )
        records = result.scalars().all()
    entries = []
    for record in records:
        entry = _hydrate(record)
        _jobs[record.id] = entry
        entries.append(entry)
    return entries


def clear() -> None:
    """Reset the store. For use in tests only."""
    _jobs.clear()
    if _session_factory is None:
        return
    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(_clear_db())
        _bg_tasks.add(task)
        task.add_done_callback(_bg_tasks.discard)
    except RuntimeError:
        pass


async def _clear_db() -> None:
    if _session_factory is None:
        return
    async with _session_factory() as session:
        await session.execute(delete(JobRecord))
        await session.commit()
