"""Models for executing a plan: per-task status, per-job aggregate state."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"  # an upstream dependency failed


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ToolCallRecord(BaseModel):
    """One LLM-issued tool call, after execution."""

    model_config = ConfigDict(extra="forbid")

    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    output: str = ""
    error: str | None = None
    duration_ms: int = 0


class TaskRun(BaseModel):
    """Execution state for a single task in a plan."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    agent_id: str
    status: TaskStatus = TaskStatus.PENDING
    started_at: datetime | None = None
    finished_at: datetime | None = None
    # The agent's final text output (assistant message after end_turn).
    output: str = ""
    # Human-readable error if status == FAILED or SKIPPED.
    error: str | None = None
    # How many LLM turns the agent used (1..max_iterations).
    iterations: int = 0
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    # Live status label updated by the runtime on each tool call ("writing files", etc.)
    # Cleared to None when the task finishes.
    current_action: str | None = None


class JobRun(BaseModel):
    """Aggregate execution state for one plan run."""

    model_config = ConfigDict(extra="forbid")

    job_id: str
    plan_id: str
    status: JobStatus = JobStatus.PENDING
    started_at: datetime
    finished_at: datetime | None = None
    # Per-task state, keyed by task id.
    tasks: dict[str, TaskRun] = Field(default_factory=dict)
    # Absolute path of the per-job workspace directory on disk.
    workspace: str | None = None
    # Top-level error if the orchestrator itself failed (vs. a task failing).
    error: str | None = None
    # GitHub PR URL, set when the job was started with open_pr=True.
    pr_url: str | None = None

    def is_terminal(self) -> bool:
        return self.status in {
            JobStatus.COMPLETED,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
        }
