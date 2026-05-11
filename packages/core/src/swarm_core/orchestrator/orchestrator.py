"""Synchronous DAG-walking orchestrator.

For each wave in topological order, runs every task in that wave via
`AgentRuntime`. Tasks within a wave currently run sequentially — parallel
execution lands in Phase 1 stage B2 (Celery). If a task fails, every task
that transitively depends on it is marked `SKIPPED`; independent branches
keep running.

The orchestrator owns the per-job workspace lifecycle (the caller passes a
path in; the orchestrator creates it if missing). It does NOT clean up —
that's a deliberate Phase 1 choice so users can inspect the produced files
after a run.
"""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from ..agents import AgentRegistry
from ..plans import Plan, TaskNode
from ..runs import JobRun, JobStatus, TaskRun, TaskStatus
from ..runtime import AgentRuntime
from ..tools import ToolContext

# Event hook signature: called after each per-task state transition with the
# updated JobRun (immutably snapshotted via model_copy). Keep it cheap — the
# orchestrator awaits it.
EventCallback = Callable[[JobRun], Awaitable[None]]


class Orchestrator:
    def __init__(
        self,
        runtime: AgentRuntime,
        agents: AgentRegistry,
    ) -> None:
        self._runtime = runtime
        self._agents = agents

    async def run(
        self,
        plan: Plan,
        *,
        spec: str,
        workspace: Path,
        on_event: EventCallback | None = None,
        max_tokens_per_task: int = 8192,
    ) -> JobRun:
        workspace = workspace.resolve()
        workspace.mkdir(parents=True, exist_ok=True)

        job = JobRun(
            job_id=secrets.token_hex(8),
            plan_id=plan.meta.plan_id,
            status=JobStatus.RUNNING,
            started_at=datetime.now(UTC),
            workspace=str(workspace),
            tasks={
                t.id: TaskRun(task_id=t.id, agent_id=t.agent_id)
                for t in plan.dag.tasks
            },
        )

        await _emit(on_event, job)

        # Detect missing agents up-front; mark those tasks failed without
        # bothering the LLM. The remaining tasks may still be runnable.
        known = {a.id for a in self._agents.list()}
        for t in plan.dag.tasks:
            if t.agent_id not in known:
                job.tasks[t.id].status = TaskStatus.FAILED
                job.tasks[t.id].error = (
                    f"agent {t.agent_id!r} is not registered"
                )

        levels = plan.dag.topological_levels()
        task_by_id = {t.id: t for t in plan.dag.tasks}

        for wave in levels:
            for task in wave:
                tr = job.tasks[task.id]
                if tr.status != TaskStatus.PENDING:
                    # Already failed (missing agent) or skipped earlier.
                    continue

                upstream_failed = [
                    d
                    for d in task.depends_on
                    if job.tasks[d].status
                    in {TaskStatus.FAILED, TaskStatus.SKIPPED}
                ]
                if upstream_failed:
                    tr.status = TaskStatus.SKIPPED
                    tr.error = (
                        f"upstream tasks failed: {sorted(upstream_failed)}"
                    )
                    await _emit(on_event, job)
                    continue

                await self._run_task(
                    task=task,
                    job=job,
                    spec=spec,
                    workspace=workspace,
                    on_event=on_event,
                    max_tokens=max_tokens_per_task,
                    task_by_id=task_by_id,
                )

        any_failed = any(
            t.status in {TaskStatus.FAILED, TaskStatus.SKIPPED}
            for t in job.tasks.values()
        )
        job.status = JobStatus.FAILED if any_failed else JobStatus.COMPLETED
        job.finished_at = datetime.now(UTC)
        await _emit(on_event, job)
        return job

    async def _run_task(
        self,
        *,
        task: TaskNode,
        job: JobRun,
        spec: str,
        workspace: Path,
        on_event: EventCallback | None,
        max_tokens: int,
        task_by_id: dict[str, TaskNode],
    ) -> None:
        tr = job.tasks[task.id]
        tr.status = TaskStatus.RUNNING
        tr.started_at = datetime.now(UTC)
        await _emit(on_event, job)

        agent = self._agents.get(task.agent_id)
        assert agent is not None  # checked at the top of run()

        source = self._agents.source(task.agent_id)
        assert source is not None
        system_prompt = (source.parent / agent.system_prompt_path).resolve().read_text(
            encoding="utf-8"
        )

        prompt = _build_task_prompt(task=task, spec=spec, task_by_id=task_by_id)
        context = ToolContext(
            workspace=workspace,
            agent_id=task.agent_id,
            task_id=task.id,
        )

        try:
            result = await self._runtime.run(
                agent,
                prompt=prompt,
                system_prompt=system_prompt,
                context=context,
                max_tokens=max_tokens,
            )
            tr.output = result.output
            tr.iterations = result.iterations
            tr.tool_calls = result.tool_calls
            tr.status = (
                TaskStatus.COMPLETED
                if result.stop_reason != "max_iterations"
                else TaskStatus.FAILED
            )
            if tr.status == TaskStatus.FAILED:
                tr.error = "max_iterations exceeded without end_turn"
        except Exception as e:
            tr.status = TaskStatus.FAILED
            tr.error = f"{type(e).__name__}: {e}"
        finally:
            tr.finished_at = datetime.now(UTC)
            await _emit(on_event, job)


def _build_task_prompt(
    *,
    task: TaskNode,
    spec: str,
    task_by_id: dict[str, TaskNode],
) -> str:
    """The per-task user message. Keep it small and consistent.

    Includes the full spec for context plus the task's id/title/description/
    deliverables and a one-line summary of each dependency (so the agent knows
    what already exists in the workspace).
    """
    lines: list[str] = [
        "# Specification",
        "",
        spec.strip() or "(empty)",
        "",
        "# Your task",
        "",
        f"**ID:** `{task.id}`  ",
        f"**Title:** {task.title}",
    ]
    if task.description:
        lines.extend(["", task.description])
    if task.deliverables:
        lines.append("")
        lines.append("**Deliverables:**")
        for d in task.deliverables:
            lines.append(f"- `{d}`")
    if task.depends_on:
        lines.append("")
        lines.append("**Upstream tasks already complete (output is in the workspace):**")
        for dep_id in task.depends_on:
            dep = task_by_id.get(dep_id)
            if dep is not None:
                lines.append(f"- `{dep_id}` — {dep.title}")
    lines.extend(
        [
            "",
            "# Working context",
            "",
            "Use the tools to read existing files and write new ones. The "
            "workspace is empty unless an upstream task already produced "
            "files. Stay focused on this task's deliverables only; another "
            "agent will handle adjacent work. When you're done, end your "
            "turn with a short summary of what you produced.",
        ]
    )
    return "\n".join(lines)


async def _emit(cb: EventCallback | None, job: JobRun) -> None:
    if cb is None:
        return
    await cb(job.model_copy(deep=True))
