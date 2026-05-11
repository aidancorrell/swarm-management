"""Plan validation endpoint.

The planner agent emits raw JSON (streamed). Before the UI renders or the
orchestrator executes, the JSON has to be validated against `TaskDag`
(shape, unique ids, no cycles) and cross-checked against the live agent
registry (assignees actually exist). This endpoint does both.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from swarm_core.plans import TaskDag

router = APIRouter(prefix="/plans", tags=["plans"])


@router.post("/validate")
async def validate_plan(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    """Validate the raw planner output.

    Body: the JSON object the planner emitted (typically `{"tasks": [...]}`).

    Returns the parsed tasks, the topological execution waves (lists of task
    ids), and a list of tasks whose `agent_id` is not present in the loaded
    registry. Validation errors come back as 422 with the Pydantic error tree.
    """
    try:
        dag = TaskDag.model_validate(payload)
    except ValidationError as e:
        # `.errors()` can include non-JSON-serializable context (the raw
        # ValueError from our validators). Round-tripping via `.json()`
        # gives us the same structure in a guaranteed-serializable form.
        raise HTTPException(status_code=422, detail=json.loads(e.json())) from e

    waves = [[t.id for t in level] for level in dag.topological_levels()]
    registry = request.app.state.agent_registry
    known = {a.id for a in registry.list()}
    unknown_agents = dag.validate_against_registry(known)

    return {
        "tasks": dag.model_dump(mode="json")["tasks"],
        "waves": waves,
        "unknown_agents": unknown_agents,
    }
