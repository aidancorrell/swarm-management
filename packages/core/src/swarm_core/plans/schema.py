"""Task DAG schema — the planner's output contract.

A `TaskDag` is a strict, validated representation of the plan the orchestrator
will execute. The schema validates *structure* (unique ids, resolvable deps,
no cycles); cross-references to the agent registry are checked separately by
`validate_against_registry` so the schema stays decoupled from the loader.

A `Plan` is `TaskDag` + `PlanMeta` — the persisted artefact tying a DAG to
the spec/model that produced it. The planner emits a bare `TaskDag`; the API
wraps it with metadata after validation.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Kebab-case, same convention as agent ids.
_KEBAB_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

Complexity = Literal["small", "medium", "large"]


class TaskNode(BaseModel):
    """A single task in the plan, assigned to one agent."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str = Field(min_length=1)
    description: str = ""
    agent_id: str
    depends_on: list[str] = Field(default_factory=list)
    # Concrete artefacts this task is responsible for (file paths, modules,
    # endpoints). Used by the reviewer to verify completion.
    deliverables: list[str] = Field(default_factory=list)
    complexity: Complexity = "medium"

    @field_validator("id", "agent_id")
    @classmethod
    def _kebab(cls, v: str) -> str:
        if not _KEBAB_RE.fullmatch(v):
            raise ValueError(
                f"must be kebab-case (lowercase letters/digits separated by '-'), "
                f"got {v!r}"
            )
        return v

    @field_validator("depends_on")
    @classmethod
    def _unique_deps(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("depends_on entries must be unique")
        for d in v:
            if not _KEBAB_RE.fullmatch(d):
                raise ValueError(
                    f"depends_on entry {d!r} must be kebab-case"
                )
        return v

    @field_validator("deliverables")
    @classmethod
    def _unique_deliverables(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("deliverables must be unique")
        return v


class TaskDag(BaseModel):
    """A plan: a non-empty list of tasks with resolvable, acyclic dependencies."""

    model_config = ConfigDict(extra="forbid")

    tasks: list[TaskNode] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_dag(self) -> TaskDag:
        ids = [t.id for t in self.tasks]
        if len(set(ids)) != len(ids):
            dupes = sorted({tid for tid in ids if ids.count(tid) > 1})
            raise ValueError(f"duplicate task ids: {dupes}")

        id_set = set(ids)
        for t in self.tasks:
            unknown = [d for d in t.depends_on if d not in id_set]
            if unknown:
                raise ValueError(
                    f"task {t.id!r}: depends_on references unknown ids: {unknown}"
                )
            if t.id in t.depends_on:
                raise ValueError(f"task {t.id!r}: cannot depend on itself")

        # Topological pass to detect cycles. Result is discarded here; callers
        # who want the waves call `topological_levels` directly.
        self._topological_levels(strict=True)
        return self

    def topological_levels(self) -> list[list[TaskNode]]:
        """Group tasks into execution waves.

        Wave 0 = tasks with no dependencies. Wave N = tasks whose dependencies
        are all in waves 0..N-1. Tasks within a wave can run in parallel.

        Raises `ValueError` if the DAG contains a cycle (this should never
        happen for an instance that survived construction, since `__init__`
        validation runs the same pass — included as a safety net).
        """
        return self._topological_levels(strict=True)

    def _topological_levels(self, *, strict: bool) -> list[list[TaskNode]]:
        by_id = {t.id: t for t in self.tasks}
        remaining: dict[str, set[str]] = {
            t.id: set(t.depends_on) for t in self.tasks
        }
        completed: set[str] = set()
        levels: list[list[TaskNode]] = []

        while remaining:
            ready = sorted(
                tid for tid, deps in remaining.items() if deps <= completed
            )
            if not ready:
                if strict:
                    raise ValueError(
                        f"task DAG contains a cycle "
                        f"(unresolved: {sorted(remaining)})"
                    )
                break
            levels.append([by_id[tid] for tid in ready])
            completed.update(ready)
            for tid in ready:
                del remaining[tid]

        return levels

    def validate_against_registry(self, registered_ids: set[str]) -> list[str]:
        """Return task ids whose `agent_id` is not in `registered_ids`.

        Empty list = every task is assigned to a known agent. The schema
        validates the SHAPE of the DAG; this validates assignments against a
        live agent registry — kept separate so the schema stays import-clean.
        """
        return [t.id for t in self.tasks if t.agent_id not in registered_ids]


class PlanMeta(BaseModel):
    """Metadata wrapping a `TaskDag` to make it a self-describing artefact.

    Populated by whoever validated the DAG (the API today; the persistence
    layer later). The fields are intentionally minimal — enough to identify
    a plan, attribute it to a model, and tell whether the source spec has
    drifted since it was generated.
    """

    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(min_length=1)
    validated_at: datetime
    # sha256 hex of the spec markdown the plan was derived from, if known.
    # Lets the UI flag "plan is stale" when the user edits the spec.
    spec_hash: str | None = None
    # The model id that the planner agent used. Useful for debugging
    # quality regressions ("why does opus-4-7 keep producing 30-task plans?").
    planner_model: str | None = None


class Plan(BaseModel):
    """A `TaskDag` plus the metadata identifying it.

    This is the unit the orchestrator consumes and (eventually) the unit the
    persistence layer stores.
    """

    model_config = ConfigDict(extra="forbid")

    dag: TaskDag
    meta: PlanMeta
