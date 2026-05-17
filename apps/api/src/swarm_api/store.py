"""In-memory job store.

Keyed by job_id. Stores the latest JobRun snapshot and a list of serialised
event payloads for SSE streaming. Uses plain Python containers (no asyncio
primitives) so it works correctly across the separate event loops that
Starlette's TestClient creates per request.

Phase 2 will swap this for a Postgres/Redis-backed store that survives
API restarts.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from swarm_core.runs import JobRun


@dataclass
class JobEntry:
    job: JobRun
    # Serialised JobRun snapshots in arrival order.
    events: list[str] = field(default_factory=list)
    done: bool = False

    def push(self, snapshot: JobRun) -> None:
        """Append a new snapshot (called from the orchestrator event callback)."""
        self.job = snapshot
        self.events.append(snapshot.model_dump_json())

    def finish(self, final: JobRun) -> None:
        """Mark job done and store the final state."""
        self.job = final
        self.done = True


# Module-level singleton.  Cleared between tests via `clear()`.
_jobs: dict[str, JobEntry] = {}


def create_entry(job: JobRun) -> JobEntry:
    entry = JobEntry(job=job)
    _jobs[job.job_id] = entry
    return entry


def get_entry(job_id: str) -> JobEntry | None:
    return _jobs.get(job_id)


def clear() -> None:
    """Reset the store.  For use in tests only."""
    _jobs.clear()
