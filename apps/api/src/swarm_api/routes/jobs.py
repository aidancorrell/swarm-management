"""Job execution endpoint.

Phase 1 stage B1: synchronous. Accepts a validated `Plan` plus the spec it
was derived from, walks the DAG via the orchestrator, returns the final
`JobRun`. Per-job workspaces live under `settings.jobs_dir` and are NOT
cleaned up — the user is expected to inspect the produced files.

Streaming progress (SSE) and Celery-backed async execution come in B2.
"""

from __future__ import annotations

from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from swarm_core.orchestrator import Orchestrator
from swarm_core.plans import Plan
from swarm_core.runs import JobRun
from swarm_core.runtime import AgentRuntime
from swarm_core.tools import ToolRegistry

from ..config import get_settings
from ..deps import get_anthropic_client, get_tool_registry
from ..logging import get_logger

router = APIRouter(prefix="/jobs", tags=["jobs"])
log = get_logger(__name__)


class JobRunRequest(BaseModel):
    plan: Plan
    spec: str


@router.post("/run", response_model=JobRun)
async def run_job(
    req: JobRunRequest,
    request: Request,
    client: AsyncAnthropic = Depends(get_anthropic_client),
    tools: ToolRegistry = Depends(get_tool_registry),
) -> JobRun:
    settings = get_settings()
    registry = request.app.state.agent_registry

    runtime = AgentRuntime(client=client, tools=tools)
    orchestrator = Orchestrator(runtime=runtime, agents=registry)

    workspace = settings.jobs_dir / req.plan.meta.plan_id
    log.info(
        "job.run.start",
        plan_id=req.plan.meta.plan_id,
        tasks=len(req.plan.dag.tasks),
        workspace=str(workspace),
    )

    job = await orchestrator.run(req.plan, spec=req.spec, workspace=workspace)

    log.info(
        "job.run.finish",
        job_id=job.job_id,
        plan_id=job.plan_id,
        status=job.status.value,
        workspace=job.workspace,
    )
    return job
