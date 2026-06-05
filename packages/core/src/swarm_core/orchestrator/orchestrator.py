"""DAG-walking orchestrator — now with parallel wave execution.

Tasks within a wave are independent (the topological sort guarantees this)
so we run them concurrently via `asyncio.gather`. Failed tasks in a wave do
not block their sibling tasks; they only skip their *downstream* dependants.

Sandbox parameters (`sandbox_mode`, `sandbox_image`) are wired into the
`ToolContext` for every task so the shell tools know whether to use Docker.

After all waves finish, a `PROJECT_GUIDE.md` is written to the workspace
root summarising the build outcome.
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from ..agents import AgentRegistry
from ..plans import Plan, TaskNode
from ..runs import JobRun, JobStatus, TaskRun, TaskStatus
from ..runtime import AgentRuntime
from ..tools import ToolContext

# Event hook: called after each per-task state transition with an immutable
# snapshot of the JobRun. Keep it cheap — the orchestrator awaits it.
EventCallback = Callable[[JobRun], Awaitable[None]]


class Orchestrator:
    def __init__(
        self,
        runtime: AgentRuntime,
        agents: AgentRegistry,
        sandbox_mode: str = "direct",
        sandbox_image: str = "swarm-sandbox:latest",
        on_agent_invocation: Callable[[str], None] | None = None,
    ) -> None:
        self._runtime = runtime
        self._agents = agents
        self._sandbox_mode = sandbox_mode
        self._sandbox_image = sandbox_image
        # Sync callback fired once per agent invocation (before the
        # runtime call). Kept simple sync — observability counter
        # increments don't need an awaitable. Keeps swarm_core
        # independent of swarm_api's observability primitives.
        self._on_agent_invocation = on_agent_invocation

    async def run(
        self,
        plan: Plan,
        *,
        spec: str,
        workspace: Path,
        job_id: str | None = None,
        on_event: EventCallback | None = None,
        max_tokens_per_task: int = 8192,
        agent_provider_overrides: dict[str, str] | None = None,
        agent_model_overrides: dict[str, str] | None = None,
        max_concurrency: int | None = None,
    ) -> JobRun:
        workspace = workspace.resolve()
        workspace.mkdir(parents=True, exist_ok=True)

        # Optional cap on how many agents run at once within a wave. None
        # (or <= 0) means unbounded — every runnable task in the wave fires
        # together. A positive value gates each task behind a shared
        # semaphore, useful for taming provider rate limits / cost.
        sem = (
            asyncio.Semaphore(max_concurrency)
            if max_concurrency and max_concurrency > 0
            else None
        )

        job = JobRun(
            job_id=job_id if job_id is not None else secrets.token_hex(8),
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

        # Pre-flag tasks whose agent is not registered.
        known = {a.id for a in self._agents.list()}
        for t in plan.dag.tasks:
            if t.agent_id not in known:
                job.tasks[t.id].status = TaskStatus.FAILED
                job.tasks[t.id].error = f"agent {t.agent_id!r} is not registered"

        levels = plan.dag.topological_levels()
        task_by_id = {t.id: t for t in plan.dag.tasks}

        for wave in levels:
            runnable: list[TaskNode] = []

            for task in wave:
                tr = job.tasks[task.id]
                if tr.status != TaskStatus.PENDING:
                    # Already pre-failed (unknown agent).
                    continue

                upstream_failed = [
                    d
                    for d in task.depends_on
                    if job.tasks[d].status in {TaskStatus.FAILED, TaskStatus.SKIPPED}
                ]
                if upstream_failed:
                    tr.status = TaskStatus.SKIPPED
                    tr.error = f"upstream tasks failed: {sorted(upstream_failed)}"
                    await _emit(on_event, job)
                    continue

                runnable.append(task)

            if runnable:

                async def _run_guarded(t: TaskNode) -> None:
                    if sem is None:
                        await self._run_task(
                            task=t,
                            job=job,
                            spec=spec,
                            workspace=workspace,
                            on_event=on_event,
                            max_tokens=max_tokens_per_task,
                            task_by_id=task_by_id,
                            agent_provider_overrides=agent_provider_overrides or {},
                            agent_model_overrides=agent_model_overrides or {},
                        )
                        return
                    async with sem:
                        await self._run_task(
                            task=t,
                            job=job,
                            spec=spec,
                            workspace=workspace,
                            on_event=on_event,
                            max_tokens=max_tokens_per_task,
                            task_by_id=task_by_id,
                            agent_provider_overrides=agent_provider_overrides or {},
                            agent_model_overrides=agent_model_overrides or {},
                        )

                await asyncio.gather(*[_run_guarded(t) for t in runnable])

        any_failed = any(
            t.status in {TaskStatus.FAILED, TaskStatus.SKIPPED}
            for t in job.tasks.values()
        )
        job.status = JobStatus.FAILED if any_failed else JobStatus.COMPLETED
        job.finished_at = datetime.now(UTC)

        _write_project_guide(job=job, plan=plan, spec=spec, workspace=workspace)

        await _emit(on_event, job)
        return job

    async def retry_task(
        self,
        job: JobRun,
        plan: Plan,
        task_id: str,
        *,
        spec: str,
        workspace: Path,
        on_event: EventCallback | None = None,
        new_agent_id: str | None = None,
        include_error: bool = True,
        max_tokens_per_task: int = 8192,
        agent_provider_overrides: dict[str, str] | None = None,
        agent_model_overrides: dict[str, str] | None = None,
    ) -> JobRun:
        """Re-run a failed task and any of its dependents that were SKIPPED.

        - If ``new_agent_id`` is given, that agent takes over the failed task
          (in-memory only — the plan on disk is not mutated).
        - If ``include_error`` is True (default), the failing task's prior
          error and output are prepended to its prompt so the agent can
          address what went wrong.
        - Tasks unrelated to the failure are not re-run.
        """
        workspace = workspace.resolve()
        workspace.mkdir(parents=True, exist_ok=True)

        task_by_id = {t.id: t for t in plan.dag.tasks}
        if task_id not in task_by_id:
            raise ValueError(f"task {task_id!r} not in plan")

        # Swap in the override agent for this retry only.
        if new_agent_id is not None:
            task_by_id[task_id] = task_by_id[task_id].model_copy(
                update={"agent_id": new_agent_id}
            )

        # Validate the (possibly overridden) agent is known.
        known = {a.id for a in self._agents.list()}
        retry_agent_id = task_by_id[task_id].agent_id
        if retry_agent_id not in known:
            raise ValueError(f"agent {retry_agent_id!r} is not registered")

        # Capture the failed attempt's context before we reset state.
        prior_tr = job.tasks[task_id]
        prior_error = prior_tr.error
        prior_output = prior_tr.output

        # Identify the set of tasks to re-run: the target + transitive
        # dependents that are currently FAILED or SKIPPED.
        affected = {task_id}
        queue = [task_id]
        while queue:
            current = queue.pop(0)
            for tid, t in task_by_id.items():
                if (
                    current in t.depends_on
                    and tid not in affected
                    and job.tasks[tid].status
                    in {TaskStatus.FAILED, TaskStatus.SKIPPED}
                ):
                    affected.add(tid)
                    queue.append(tid)

        # Reset affected task runs to PENDING with the (possibly overridden) agent.
        for tid in affected:
            job.tasks[tid] = TaskRun(
                task_id=tid, agent_id=task_by_id[tid].agent_id
            )

        # Job is alive again.
        job.status = JobStatus.RUNNING
        job.finished_at = None
        job.error = None
        await _emit(on_event, job)

        # Walk waves, but only execute affected tasks. Upstream tasks outside
        # `affected` are already COMPLETED so their dependents may proceed.
        levels = plan.dag.topological_levels()

        for wave in levels:
            runnable: list[TaskNode] = []
            for raw_task in wave:
                if raw_task.id not in affected:
                    continue
                # Use the override map (so the retry agent_id wins if set).
                t = task_by_id[raw_task.id]
                tr = job.tasks[t.id]

                upstream_failed = [
                    d
                    for d in t.depends_on
                    if job.tasks[d].status
                    in {TaskStatus.FAILED, TaskStatus.SKIPPED}
                ]
                if upstream_failed:
                    tr.status = TaskStatus.SKIPPED
                    tr.error = f"upstream tasks failed: {sorted(upstream_failed)}"
                    await _emit(on_event, job)
                    continue

                runnable.append(t)

            if runnable:
                await asyncio.gather(
                    *[
                        self._run_task(
                            task=t,
                            job=job,
                            spec=spec,
                            workspace=workspace,
                            on_event=on_event,
                            max_tokens=max_tokens_per_task,
                            task_by_id=task_by_id,
                            agent_provider_overrides=agent_provider_overrides or {},
                            agent_model_overrides=agent_model_overrides or {},
                            retry_context=(
                                (prior_error, prior_output)
                                if t.id == task_id and include_error
                                else None
                            ),
                        )
                        for t in runnable
                    ]
                )

        any_failed = any(
            t.status in {TaskStatus.FAILED, TaskStatus.SKIPPED}
            for t in job.tasks.values()
        )
        job.status = JobStatus.FAILED if any_failed else JobStatus.COMPLETED
        job.finished_at = datetime.now(UTC)

        _write_project_guide(job=job, plan=plan, spec=spec, workspace=workspace)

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
        agent_provider_overrides: dict[str, str] | None = None,
        agent_model_overrides: dict[str, str] | None = None,
        retry_context: tuple[str | None, str] | None = None,
    ) -> None:
        tr = job.tasks[task.id]
        tr.status = TaskStatus.RUNNING
        tr.started_at = datetime.now(UTC)
        # Reset prior-attempt fields so the snapshot doesn't show stale data.
        tr.error = None
        tr.output = ""
        tr.iterations = 0
        tr.tool_calls = []
        await _emit(on_event, job)

        agent = self._agents.get(task.agent_id)
        assert agent is not None

        source = self._agents.source(task.agent_id)
        assert source is not None
        system_prompt = (source.parent / agent.system_prompt_path).resolve().read_text(
            encoding="utf-8"
        )

        prompt = _build_task_prompt(
            task=task, spec=spec, task_by_id=task_by_id, retry_context=retry_context,
        )
        context = ToolContext(
            workspace=workspace,
            agent_id=task.agent_id,
            task_id=task.id,
            sandbox_mode=self._sandbox_mode,
            sandbox_image=self._sandbox_image,
        )

        provider_override = (agent_provider_overrides or {}).get(task.agent_id)
        model_override = (agent_model_overrides or {}).get(task.agent_id)

        async def _on_tool(tool_name: str) -> None:
            tr.current_action = _TOOL_ACTION.get(tool_name, tool_name.replace("_", " "))
            await _emit(on_event, job)

        async def _on_status(msg: str) -> None:
            tr.current_action = msg
            await _emit(on_event, job)

        if self._on_agent_invocation is not None:
            # Observability is best-effort; never break a real run
            # because a counter increment raised.
            import contextlib

            with contextlib.suppress(Exception):
                self._on_agent_invocation(task.agent_id)

        try:
            result = await self._runtime.run(
                agent,
                prompt=prompt,
                system_prompt=system_prompt,
                context=context,
                max_tokens=max_tokens,
                provider_override=provider_override,
                model_override=model_override,
                on_tool_call=_on_tool,
                on_status_message=_on_status,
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
            tr.current_action = None
            tr.finished_at = datetime.now(UTC)
            await _emit(on_event, job)


def _build_task_prompt(
    *,
    task: TaskNode,
    spec: str,
    task_by_id: dict[str, TaskNode],
    retry_context: tuple[str | None, str] | None = None,
) -> str:
    """Per-task user message: spec + task metadata + dependency context.

    When ``retry_context`` is supplied, the previous attempt's error and
    output are appended so the agent can address what went wrong.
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
    if retry_context is not None:
        prior_error, prior_output = retry_context
        truncated_output = (prior_output or "")[:1500]
        lines.extend(
            [
                "",
                "# Previous attempt failed",
                "",
                "Your last attempt at this task ended with the following error:",
                "",
                f"```\n{prior_error or '(no error message — likely max_iterations exceeded)'}\n```",
                "",
                "Last output from the previous attempt (truncated):",
                "",
                f"```\n{truncated_output or '(no output)'}\n```",
                "",
                "Please try again, addressing the failure. First read any files the "
                "previous attempt may have created so you don't redo completed work.",
            ]
        )
    return "\n".join(lines)


def _write_project_guide(
    *,
    job: JobRun,
    plan: Plan,
    spec: str,
    workspace: Path,
) -> None:
    """Write PROJECT_GUIDE.md to the workspace root."""
    completed = sum(1 for t in job.tasks.values() if t.status == TaskStatus.COMPLETED)
    total = len(job.tasks)

    lines: list[str] = [
        "# Project Guide",
        "",
        "> Auto-generated by swarm after the build.",
        "",
        "## Specification",
        "",
        spec[:800].strip() + ("..." if len(spec) > 800 else ""),
        "",
        "## Build Summary",
        "",
        f"- **Job ID:** `{job.job_id}`",
        f"- **Plan ID:** `{job.plan_id}`",
        f"- **Status:** {job.status.value}",
        f"- **Tasks:** {completed}/{total} completed",
        "",
        "## Task Results",
        "",
    ]

    _STATUS_ICON = {
        "completed": "✅",
        "failed": "❌",
        "skipped": "⚠️",
        "running": "🔄",
        "pending": "⏳",
    }

    for task in plan.dag.tasks:
        tr = job.tasks.get(task.id)
        status_val = tr.status.value if tr else "unknown"
        icon = _STATUS_ICON.get(status_val, "•")
        lines.append(f"### {icon} `{task.id}` — {task.title}")
        lines.append(f"- **Agent:** `{task.agent_id}`")
        lines.append(f"- **Status:** {status_val}")
        if tr and tr.error:
            lines.append(f"- **Error:** {tr.error}")
        if tr and tr.output:
            summary = tr.output[:300]
            if len(tr.output) > 300:
                summary += "..."
            lines.append(f"- **Output:** {summary}")
        lines.append("")

    with contextlib.suppress(OSError):
        (workspace / "PROJECT_GUIDE.md").write_text("\n".join(lines), encoding="utf-8")


async def _emit(cb: EventCallback | None, job: JobRun) -> None:
    if cb is None:
        return
    await cb(job.model_copy(deep=True))


_TOOL_ACTION: dict[str, str] = {
    "write_file": "writing files",
    "read_file": "reading code",
    "list_files": "scanning workspace",
    "execute_shell": "running commands",
    "run_tests": "running tests",
    "code_search": "searching codebase",
}
