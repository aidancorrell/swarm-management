"""End-to-end "from prompt to PR" pipeline.

The frontend today drives the architect → planner → orchestrator chain
step-by-step. Webhook-spawned jobs (Phase B4) need to do the same chain
unattended in a single call. This module is that call.

The pipeline:
  1. Stream the architect agent on the raw prompt → spec markdown.
  2. Stream the planner agent on the spec → DAG JSON.
  3. Parse + validate the DAG against the live agent registry → Plan.
  4. Run the orchestrator on the Plan.
  5. Optionally open a PR + post a follow-up comment.

Each step that fails returns a JobRun in FAILED state with `error` set,
so the caller can surface a sane message back to GitHub (or the UI).

Kept small and synchronous-looking on purpose. Background scheduling
is the caller's responsibility.
"""

from __future__ import annotations

import json
import secrets as stdlib_secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Request
from swarm_core.orchestrator import Orchestrator
from swarm_core.plans import Plan, PlanMeta, TaskDag
from swarm_core.providers import ProviderRegistry
from swarm_core.runs import JobRun, JobStatus, TaskRun
from swarm_core.runtime import AgentRuntime
from swarm_core.tools import default_registry

from . import store as _store_mod
from .config import Settings
from .logging import get_logger

log = get_logger(__name__)

OnEvent = Callable[[JobRun], Awaitable[None]] | None


async def _run_agent_to_string(
    *,
    request: Request,
    provider_registry: ProviderRegistry,
    agent_id: str,
    prompt: str,
    max_tokens: int = 8192,
) -> str:
    """Run a streaming agent to completion and return the full string."""
    agent_registry = request.app.state.agent_registry
    agent = agent_registry.get(agent_id)
    if agent is None:
        raise RuntimeError(f"agent {agent_id!r} not loaded")
    source = agent_registry.source(agent_id)
    assert source is not None
    system_prompt = (source.parent / agent.system_prompt_path).resolve().read_text(
        encoding="utf-8"
    )
    provider = provider_registry.get_streaming(agent.model.provider or "anthropic")
    extra: dict = {}
    if agent.model.temperature is not None:
        extra["temperature"] = agent.model.temperature

    chunks: list[str] = []
    async for chunk in provider.complete(
        messages=[{"role": "user", "content": prompt}],
        model=agent.model.preferred,
        system=system_prompt,
        max_tokens=max_tokens,
        **extra,
    ):
        chunks.append(chunk)
    return "".join(chunks)


def _extract_dag_json(planner_output: str) -> dict:
    """Pull the first balanced JSON object out of the planner's output.

    Planner agents sometimes wrap the DAG in prose or fenced code blocks
    — strip both. Falls back to raising if no parseable object is found.
    """
    # Try fenced code block first.
    if "```json" in planner_output:
        start = planner_output.index("```json") + len("```json")
        end = planner_output.index("```", start)
        return json.loads(planner_output[start:end].strip())
    if "```" in planner_output:
        start = planner_output.index("```") + 3
        end = planner_output.index("```", start)
        return json.loads(planner_output[start:end].strip())

    # Otherwise find the outermost { ... }.
    start = planner_output.find("{")
    if start == -1:
        raise ValueError("planner output contained no JSON object")
    depth = 0
    for i in range(start, len(planner_output)):
        if planner_output[i] == "{":
            depth += 1
        elif planner_output[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(planner_output[start : i + 1])
    raise ValueError("planner output had an unbalanced JSON object")


async def run_full_pipeline(
    *,
    request: Request,
    provider_registry: ProviderRegistry,
    settings: Settings,
    workspace_id: str,
    prompt: str,
    on_event: OnEvent = None,
) -> JobRun:
    """Architect → planner → orchestrator. Returns the final JobRun.

    The intermediate spec + plan are not persisted as standalone artifacts
    today — only the final JobRun is. (See ROADMAP B4-spawn-followup for
    surfacing the intermediate artifacts in the UI.)
    """
    job_id = stdlib_secrets.token_hex(8)
    workspace = settings.jobs_dir / job_id
    started_at = datetime.now(UTC)

    # Placeholder job we can update + push to the SSE stream as we go.
    placeholder = JobRun(
        job_id=job_id,
        plan_id="(pending)",
        status=JobStatus.RUNNING,
        started_at=started_at,
        workspace=str(workspace),
        tasks={},
    )
    entry = _store_mod.create_entry(
        placeholder, workspace_id=workspace_id, spec=""
    )
    if on_event:
        await on_event(placeholder)

    # --- 1. Architect ---------------------------------------------------
    try:
        spec = await _run_agent_to_string(
            request=request,
            provider_registry=provider_registry,
            agent_id="architect",
            prompt=prompt,
        )
        entry.spec = spec
        log.info("auto.architect.done", job_id=job_id, spec_len=len(spec))
    except Exception as exc:
        return await _fail(entry, placeholder, f"architect failed: {exc}")

    # --- 2. Planner -----------------------------------------------------
    try:
        planner_out = await _run_agent_to_string(
            request=request,
            provider_registry=provider_registry,
            agent_id="planner",
            prompt=f"## Spec\n\n{spec}",
        )
        dag_json = _extract_dag_json(planner_out)
        log.info(
            "auto.planner.done",
            job_id=job_id,
            tasks=len(dag_json.get("tasks", [])),
        )
    except Exception as exc:
        return await _fail(entry, placeholder, f"planner failed: {exc}")

    # --- 3. Validate ----------------------------------------------------
    try:
        dag = TaskDag.model_validate(dag_json)
        agent_registry = request.app.state.agent_registry
        unknown_task_ids = dag.validate_against_registry(
            {a.id for a in agent_registry.list()}
        )
        if unknown_task_ids:
            # Surface both the offending task ids AND the agent ids
            # they tried to reference — much easier to debug than just
            # "task t1 has an unknown agent".
            unknown_agents = sorted(
                {t.agent_id for t in dag.tasks if t.id in unknown_task_ids}
            )
            raise RuntimeError(
                f"planner produced tasks for unknown agents: {unknown_agents} "
                f"(in tasks {sorted(unknown_task_ids)})"
            )
        plan = Plan(
            dag=dag,
            meta=PlanMeta(
                plan_id=stdlib_secrets.token_hex(8),
                validated_at=datetime.now(UTC),
                spec_hash=None,
                planner_model=None,
            ),
        )
        entry.plan = plan
    except Exception as exc:
        return await _fail(entry, placeholder, f"plan validation failed: {exc}")

    # Re-seed task state on the placeholder so the SSE stream looks normal.
    placeholder = placeholder.model_copy(
        update={
            "plan_id": plan.meta.plan_id,
            "tasks": {
                t.id: TaskRun(task_id=t.id, agent_id=t.agent_id)
                for t in dag.tasks
            },
        }
    )
    await entry.push(placeholder)

    # --- 4. Orchestrator -----------------------------------------------
    from .observability import counters as _obs_counters

    tools = default_registry()
    runtime = AgentRuntime(client=provider_registry, tools=tools)
    orchestrator = Orchestrator(
        runtime=runtime,
        agents=request.app.state.agent_registry,
        sandbox_mode=settings.sandbox_mode,
        sandbox_image=settings.sandbox_image,
        on_agent_invocation=_obs_counters.record_agent_invocation,
    )

    async def _proxy_event(snapshot: JobRun) -> None:
        await entry.push(snapshot)
        if on_event:
            await on_event(snapshot)

    try:
        final = await orchestrator.run(
            plan,
            spec=spec,
            workspace=workspace,
            job_id=job_id,
            on_event=_proxy_event,
        )
        await entry.finish(final)
        return final
    except Exception as exc:
        return await _fail(entry, placeholder, f"orchestrator failed: {exc}")


async def _fail(
    entry: _store_mod.JobEntry, current: JobRun, reason: str
) -> JobRun:
    failed = current.model_copy(
        update={
            "status": JobStatus.FAILED,
            "error": reason,
            "finished_at": datetime.now(UTC),
        }
    )
    await entry.finish(failed)
    log.error("auto.pipeline.failed", job_id=current.job_id, error=reason)
    return failed


# ---------------------------------------------------------------------------
# Helpers exposed for webhook handlers
# ---------------------------------------------------------------------------


def parse_swarm_mention(comment_body: str) -> str | None:
    """Return the prompt after `@swarm` in an issue/PR comment, or None.

    Matches the most common shapes:
      "@swarm fix the off-by-one"
      "@swarm  fix the off-by-one\n\nrelated to #42"
    Leading whitespace is tolerated; case-insensitive.
    """
    stripped = comment_body.lstrip()
    lower = stripped.lower()
    if not lower.startswith("@swarm"):
        return None
    # The character right after @swarm should be whitespace or end-of-string.
    if len(stripped) > len("@swarm") and not stripped[len("@swarm")].isspace():
        return None
    prompt = stripped[len("@swarm") :].strip()
    return prompt or None


def workspace_path_for(settings: Settings, job_id: str) -> Path:
    return settings.jobs_dir / job_id
