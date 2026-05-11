"""Task plans — the planner's output format.

A `TaskDag` is the structured JSON the `planner` agent produces from an
approved spec: a list of typed tasks with dependencies, each assigned to a
built-in agent. The orchestrator (Phase 1 stage B) consumes it. The schema
is the spine of Phase 1; downstream views, persistence, and execution all
key off it.
"""

from .schema import Complexity, Plan, PlanMeta, TaskDag, TaskNode

__all__ = ["Complexity", "Plan", "PlanMeta", "TaskDag", "TaskNode"]
