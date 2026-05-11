"""Plan validation endpoint.

The planner agent emits raw JSON (streamed). Before the UI renders or the
orchestrator executes, the JSON has to be validated against `TaskDag`
(shape, unique ids, no cycles) and cross-checked against the live agent
registry. This endpoint does both, and returns a `Plan` (DAG + metadata).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError
from swarm_core.plans import Plan, PlanMeta, TaskDag

router = APIRouter(prefix="/plans", tags=["plans"])


class PlanValidateRequest(BaseModel):
    # The raw object the planner agent emitted, e.g. {"tasks": [...]}.
    dag: dict[str, Any]
    # Optional original spec markdown — used to compute spec_hash for staleness
    # detection in the UI.
    spec: str | None = None
    # The model id that produced the dag, if known. Surfaced in meta.
    planner_model: str | None = Field(default=None)


@router.post("/validate")
async def validate_plan(
    req: PlanValidateRequest, request: Request
) -> dict[str, Any]:
    """Validate the raw planner output and wrap it with metadata.

    Returns:
      `plan` — the validated DAG + metadata (id, timestamp, optional hashes)
      `waves` — list of task-id groups, in topological order
      `unknown_agents` — task ids whose `agent_id` is not in the registry
    """
    try:
        dag = TaskDag.model_validate(req.dag)
    except ValidationError as e:
        # `.errors()` can include non-JSON-serializable context (the raw
        # ValueError from our validators). Round-tripping via `.json()`
        # gives us the same structure in a guaranteed-serializable form.
        raise HTTPException(status_code=422, detail=json.loads(e.json())) from e

    waves = [[t.id for t in level] for level in dag.topological_levels()]
    registry = request.app.state.agent_registry
    known = {a.id for a in registry.list()}
    unknown_agents = dag.validate_against_registry(known)

    spec_hash = (
        hashlib.sha256(req.spec.encode("utf-8")).hexdigest()
        if req.spec is not None
        else None
    )
    plan = Plan(
        dag=dag,
        meta=PlanMeta(
            plan_id=secrets.token_hex(8),
            validated_at=datetime.now(UTC),
            spec_hash=spec_hash,
            planner_model=req.planner_model,
        ),
    )

    return {
        "plan": plan.model_dump(mode="json"),
        "waves": waves,
        "unknown_agents": unknown_agents,
    }
