"""Job store: in-memory cache backed by synchronous Postgres writes.

The events list (SSE buffer) stays in memory — it's intentionally
transient. State transitions (push/finish) are persisted synchronously
so a successful return means the change is durable.

Earlier versions used fire-and-forget background writes; we found that
made write failures invisible and could lose the terminal state if the
API was restarted mid-job. The synchronous path costs a small amount of
latency per snapshot but is correct under partial-failure conditions.
Task-level normalization (a `task_runs` table) is a separate follow-up
once we add tenant scoping.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from swarm_core.plans import Plan
from swarm_core.runs import JobRun, JobStatus

from .db import SOLO_WORKSPACE_ID, JobRecord
from .logging import get_logger
from .observability import counters

_log = get_logger(__name__)

# Module-level singletons — reset between tests via init_store / clear.
_jobs: dict[str, JobEntry] = {}
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker | None = None


class PersistenceError(RuntimeError):
    """Raised when a terminal-state write fails and the caller must handle it."""


@dataclass
class JobEntry:
    job: JobRun
    plan: Plan | None = None
    spec: str = ""
    workspace_id: str = SOLO_WORKSPACE_ID
    # Serialised JobRun snapshots in arrival order (transient, not persisted).
    events: list[str] = field(default_factory=list)
    done: bool = False
    # Per-entry lock that serialises push/finish against the DB. The
    # orchestrator drives these sequentially in production, but the
    # lock is cheap insurance against future callers (retries, parallel
    # event sources) — and prevents UNIQUE-constraint races where two
    # concurrent `session.merge` calls both decide INSERT before either
    # commits. Created lazily so JobEntry stays a plain dataclass.
    _persist_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    async def push(self, snapshot: JobRun) -> None:
        """Persist an interim snapshot. Errors are logged but not raised —
        a failed mid-flight write doesn't justify killing the running job,
        since the in-memory state and SSE stream are still consistent."""
        self.job = snapshot
        self.events.append(snapshot.model_dump_json())
        async with self._persist_lock:
            try:
                await _persist(self, done=False)
            except Exception as exc:
                _log.warning(
                    "store.persist.push.failed",
                    job_id=self.job.job_id,
                    error=str(exc),
                )

    async def finish(self, final: JobRun) -> PersistenceError | None:
        """Persist the terminal state. Returns a PersistenceError on failure
        rather than raising — callers (background tasks) typically can't
        propagate exceptions, and we still want the in-memory state to flip
        to done so SSE consumers see the final payload."""
        self.job = final
        self.done = True
        if final.status == JobStatus.COMPLETED:
            counters.jobs_completed_total += 1
        elif final.status == JobStatus.FAILED:
            counters.jobs_failed_total += 1
        # Track wall-clock duration when both ends are populated. We
        # don't want negative durations from clock skew or partial
        # snapshots, so cap to >= 0.
        if final.started_at and final.finished_at:
            seconds = max(
                0.0, (final.finished_at - final.started_at).total_seconds()
            )
            counters.record_job_duration(final.status.value, seconds)
        async with self._persist_lock:
            try:
                await _persist(self, done=True)
                return None
            except Exception as exc:
                err = PersistenceError(
                    f"failed to persist terminal state for job {final.job_id}: {exc}"
                )
                _log.error(
                    "store.persist.finish.failed",
                    job_id=final.job_id,
                    error=str(exc),
                )
                return err


async def _persist(entry: JobEntry, *, done: bool) -> None:
    if _session_factory is None:
        return
    now = datetime.now(UTC)
    plan_json = entry.plan.model_dump_json() if entry.plan is not None else "{}"
    job_json = entry.job.model_dump_json()
    job_id = entry.job.job_id

    async with _session_factory() as session:
        record = JobRecord(
            id=job_id,
            workspace_id=entry.workspace_id,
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


def create_entry(
    job: JobRun,
    *,
    workspace_id: str = SOLO_WORKSPACE_ID,
    plan: Plan | None = None,
    spec: str = "",
) -> JobEntry:
    entry = JobEntry(job=job, plan=plan, spec=spec, workspace_id=workspace_id)
    _jobs[job.job_id] = entry
    counters.jobs_started_total += 1
    return entry


def get_entry(job_id: str, *, workspace_id: str | None = None) -> JobEntry | None:
    """Look up a job in the in-memory cache. If workspace_id is provided,
    returns None when the cached entry belongs to a different workspace
    (treat as not-found from this caller's perspective)."""
    entry = _jobs.get(job_id)
    if entry is None:
        return None
    if workspace_id is not None and entry.workspace_id != workspace_id:
        return None
    return entry


async def get_entry_async(
    job_id: str, *, workspace_id: str | None = None
) -> JobEntry | None:
    """Async variant that falls back to the DB if not in cache."""
    cached = get_entry(job_id, workspace_id=workspace_id)
    if cached is not None:
        return cached
    if _session_factory is None:
        return None
    async with _session_factory() as session:
        record = await session.get(JobRecord, job_id)
        if record is None:
            return None
        if workspace_id is not None and record.workspace_id != workspace_id:
            return None
        return _hydrate(record)


async def list_entries(*, workspace_id: str | None = None) -> list[JobEntry]:
    """Return job entries for a workspace.

    Always includes in-memory entries first (they have live SSE state),
    then supplements with any DB-only records (jobs from prior runs that
    were not loaded at startup). When `workspace_id` is None, returns
    everything — used by internal callers only.
    """
    if _session_factory is None:
        live = list(_jobs.values())
        if workspace_id is None:
            return live
        return [e for e in live if e.workspace_id == workspace_id]

    merged: dict[str, JobEntry] = {
        jid: e
        for jid, e in _jobs.items()
        if workspace_id is None or e.workspace_id == workspace_id
    }

    async with _session_factory() as session:
        stmt = select(JobRecord).order_by(JobRecord.created_at.desc())
        if workspace_id is not None:
            stmt = stmt.where(JobRecord.workspace_id == workspace_id)
        result = await session.execute(stmt)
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
    return JobEntry(
        job=job,
        plan=plan,
        spec=record.spec,
        workspace_id=record.workspace_id,
        done=record.done,
    )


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
    """Reset the in-memory cache. For use in tests only.

    DB state is left intact — tests that need a clean DB get a fresh
    in-memory SQLite from the `client` fixture's monkeypatch on
    DATABASE_URL."""
    _jobs.clear()
