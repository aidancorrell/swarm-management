"""Job execution routes.

Three ways to run a job:

  POST /jobs/run    (Phase 1 B1 legacy, synchronous) — blocks until done,
                    returns the final JobRun.  Kept for backwards compat
                    and simple local testing.

  POST /jobs        (Phase 1 B2, async) — starts the job in the background,
                    returns {job_id, plan_id} immediately with HTTP 202.
                    Stream progress via GET /jobs/{id}/events.

  GET  /jobs              — list all jobs (newest first).
  GET  /jobs/{id}           — poll current JobRun state.
  GET  /jobs/{id}/events    — SSE stream of JobRun snapshots (one event per
                              state transition, final event on done).
  GET  /jobs/{id}/download  — download the workspace as a zip archive.
"""

from __future__ import annotations

import asyncio
import io
import secrets
import zipfile
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from swarm_core.orchestrator import Orchestrator
from swarm_core.plans import Plan
from swarm_core.providers import ProviderRegistry
from swarm_core.runs import JobRun, JobStatus, TaskRun
from swarm_core.runtime import AgentRuntime
from swarm_core.tools import CodeSearchTool, ToolRegistry, default_registry

from .. import auto_pipeline as _auto_pipeline
from .. import github_app as _github_app
from .. import repo_store as _repo_store
from .. import store as _store_mod
from .. import target_dir as _target_dir
from ..auth import AuthContext, get_auth_context
from ..config import get_settings
from ..db import GitHubInstallationRecord
from ..deps import get_provider_registry
from ..logging import get_logger
from ..observability import counters as _observability_counters
from ..rate_limit import JOBS_FROM_PROMPT_LIMITER, make_ip_rate_limit_dep

router = APIRouter(prefix="/jobs", tags=["jobs"])
log = get_logger(__name__)


class FromPromptRequest(BaseModel):
    prompt: str


class JobRunRequest(BaseModel):
    plan: Plan
    spec: str
    agent_provider_overrides: dict[str, str] = {}  # agent_id → provider name
    agent_model_overrides: dict[str, str] = {}  # agent_id → model name
    repo_id: str | None = None
    open_pr: bool = False  # if True, push branch + open PR on job completion
    pr_title: str | None = None  # defaults to plan_id if None
    pr_target_branch: str = "main"
    pr_draft: bool = False
    # Optional absolute path the orchestrator should write into instead
    # of `$JOBS_DIR/<job_id>`. Most useful for greenfield self-host runs
    # — the user picks where the scaffolded project lands so they don't
    # have to `mv` it out of `/tmp` afterwards. None falls back to the
    # default (scratch under JOBS_DIR).
    target_dir: str | None = None
    # Optional cap on how many agents run concurrently within a DAG wave.
    # None means unbounded (every independent task in a wave fires at once).
    # A positive value throttles the wave behind a semaphore — useful for
    # staying under provider rate limits or controlling cost on wide plans.
    max_concurrency: int | None = Field(default=None, ge=1)


async def _resolve_github_token(
    request: Request, workspace_id: str
) -> str:
    """Return a token for opening a PR on behalf of this workspace.

    Preference order:
      1. GitHub App installation token (preferred) — minted from the
         workspace's first linked installation. Multi-tenant safe.
      2. Legacy `GITHUB_TOKEN` env PAT (single-tenant self-host).
    Returns empty string if neither is available; the caller logs and
    skips the PR step.
    """
    settings = get_settings()
    if settings.github_app_id and settings.github_app_private_key:
        try:
            async with request.app.state.session_factory() as session:
                result = await session.execute(
                    select(GitHubInstallationRecord)
                    .where(GitHubInstallationRecord.workspace_id == workspace_id)
                    .where(GitHubInstallationRecord.suspended_at.is_(None))
                    .order_by(GitHubInstallationRecord.created_at)
                )
                installation = result.scalars().first()
            if installation is not None:
                return await _github_app.installation_token(
                    installation_id=installation.github_installation_id,
                    app_id=settings.github_app_id,
                    private_key_pem=settings.github_app_private_key,
                )
        except Exception as exc:
            # Fall through to PAT on transient App-token failures.
            log.warning(
                "github.install_token.fallback",
                workspace_id=workspace_id,
                error=str(exc),
            )
    return settings.github_token


def _build_tools(repo_id: str | None) -> ToolRegistry:
    """Build a ToolRegistry, optionally injecting a CodeSearchTool for the given repo."""
    tools = default_registry()
    if repo_id:

        async def _search(
            repo_id: str,
            query: str,
            kind: str = "both",
            limit: int = 10,
        ) -> dict:
            results: dict = {}
            if kind in ("symbols", "both"):
                syms = await _repo_store.search_symbols(repo_id, query, limit)
                results["symbols"] = [
                    {
                        "name": s.name,
                        "qualified_name": s.qualified_name,
                        "type": s.symbol_type,
                        "file": s.file_path,
                        "lines": f"{s.line_start}-{s.line_end}",
                    }
                    for s in syms
                ]
            if kind in ("chunks", "both"):
                chunks = await _repo_store.search_chunks(repo_id, query, limit)
                results["chunks"] = [
                    {
                        "file": c.file_path,
                        "lines": f"{c.line_start}-{c.line_end}",
                        "content": c.content[:500],
                    }
                    for c in chunks
                ]
            return results

        tools.register(CodeSearchTool(search_fn=_search, repo_id=repo_id))
    return tools


# ---------------------------------------------------------------------------
# Legacy synchronous endpoint (B1 — kept for backwards compat + tests)
# ---------------------------------------------------------------------------


@router.post("/run", response_model=JobRun)
async def run_job(
    req: JobRunRequest,
    request: Request,
    provider_registry: ProviderRegistry = Depends(get_provider_registry),
    ctx: AuthContext = Depends(get_auth_context),
) -> JobRun:
    settings = get_settings()
    registry = request.app.state.agent_registry

    tools = _build_tools(req.repo_id)
    runtime = AgentRuntime(client=provider_registry, tools=tools)
    orchestrator = Orchestrator(
        runtime=runtime,
        agents=registry,
        sandbox_mode=settings.sandbox_mode,
        sandbox_image=settings.sandbox_image,
        on_agent_invocation=_observability_counters.record_agent_invocation,
    )

    if req.target_dir:
        try:
            workspace = _target_dir.resolve_target_dir(
                req.target_dir, allowlist_roots=settings.target_dir_roots
            )
        except _target_dir.TargetDirError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        workspace = settings.jobs_dir / req.plan.meta.plan_id
    log.info(
        "job.run.start",
        plan_id=req.plan.meta.plan_id,
        tasks=len(req.plan.dag.tasks),
        workspace=str(workspace),
    )

    job = await orchestrator.run(
        req.plan,
        spec=req.spec,
        workspace=workspace,
        agent_provider_overrides=req.agent_provider_overrides or None,
        agent_model_overrides=req.agent_model_overrides or None,
        max_concurrency=req.max_concurrency,
    )

    if req.open_pr and req.repo_id:
        repo_record = _repo_store.get_repo(req.repo_id, workspace_id=ctx.workspace_id)
        if repo_record and repo_record.url:
            from ..github import GitHubError, build_pr_body, push_branch_and_open_pr

            try:
                branch = f"swarm/job-{job.job_id}"
                title = req.pr_title or req.plan.meta.plan_id
                token = await _resolve_github_token(request, ctx.workspace_id)
                if not token:
                    raise GitHubError(
                        "no GitHub credentials configured for this workspace"
                    )
                body = build_pr_body(
                    job_id=job.job_id,
                    plan_id=job.plan_id,
                    spec=req.spec,
                    task_titles=[t.title for t in req.plan.dag.tasks],
                    public_origin=settings.public_origin,
                )
                pr_url = await push_branch_and_open_pr(
                    workspace=workspace,
                    repo_url=repo_record.url,
                    branch_name=branch,
                    pr_title=title,
                    pr_body=body,
                    github_token=token,
                    target_branch=req.pr_target_branch,
                    draft=req.pr_draft,
                )
                job = job.model_copy(update={"pr_url": pr_url})
                log.info("job.pr.opened", job_id=job.job_id, pr_url=pr_url)
            except GitHubError as e:
                log.warning("job.pr.failed", job_id=job.job_id, error=str(e))

    log.info(
        "job.run.finish",
        job_id=job.job_id,
        plan_id=job.plan_id,
        status=job.status.value,
    )

    # Register in store so the download endpoint can find it.
    entry = _store_mod.create_entry(
        job, workspace_id=ctx.workspace_id, plan=req.plan, spec=req.spec
    )
    await entry.finish(job)

    return job


# ---------------------------------------------------------------------------
# Async job start + SSE streaming (B2)
# ---------------------------------------------------------------------------


@router.post("", status_code=202)
async def start_job(
    req: JobRunRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    provider_registry: ProviderRegistry = Depends(get_provider_registry),
    ctx: AuthContext = Depends(get_auth_context),
) -> dict:
    settings = get_settings()
    registry = request.app.state.agent_registry

    job_id = secrets.token_hex(8)
    if req.target_dir:
        try:
            workspace = _target_dir.resolve_target_dir(
                req.target_dir, allowlist_roots=settings.target_dir_roots
            )
        except _target_dir.TargetDirError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        workspace = settings.jobs_dir / job_id
    initial_job = JobRun(
        job_id=job_id,
        plan_id=req.plan.meta.plan_id,
        status=JobStatus.PENDING,
        started_at=datetime.now(UTC),
        workspace=str(workspace),
        tasks={
            t.id: TaskRun(task_id=t.id, agent_id=t.agent_id)
            for t in req.plan.dag.tasks
        },
    )
    entry = _store_mod.create_entry(
        initial_job, workspace_id=ctx.workspace_id, plan=req.plan, spec=req.spec
    )

    tools = _build_tools(req.repo_id)
    runtime = AgentRuntime(client=provider_registry, tools=tools)
    orchestrator = Orchestrator(
        runtime=runtime,
        agents=registry,
        sandbox_mode=settings.sandbox_mode,
        sandbox_image=settings.sandbox_image,
        on_agent_invocation=_observability_counters.record_agent_invocation,
    )
    # `workspace` was already resolved above (target_dir override vs.
    # JOBS_DIR/<job_id>). Don't reassign — that would silently drop the
    # user's target_dir.

    async def run_bg() -> None:
        async def on_event(snapshot: JobRun) -> None:
            await entry.push(snapshot)

        log.info("job.async.start", job_id=job_id, plan_id=req.plan.meta.plan_id)
        try:
            final = await orchestrator.run(
                req.plan,
                spec=req.spec,
                workspace=workspace,
                job_id=job_id,
                on_event=on_event,
                agent_provider_overrides=req.agent_provider_overrides or None,
                agent_model_overrides=req.agent_model_overrides or None,
                max_concurrency=req.max_concurrency,
            )

            if req.open_pr and req.repo_id:
                repo_record = _repo_store.get_repo(
                    req.repo_id, workspace_id=ctx.workspace_id
                )
                if repo_record and repo_record.url:
                    from ..github import (
                        GitHubError,
                        build_pr_body,
                        push_branch_and_open_pr,
                    )

                    try:
                        branch = f"swarm/job-{job_id}"
                        title = req.pr_title or req.plan.meta.plan_id
                        token = await _resolve_github_token(
                            request, ctx.workspace_id
                        )
                        if not token:
                            raise GitHubError(
                                "no GitHub credentials configured for this workspace"
                            )
                        body = build_pr_body(
                            job_id=job_id,
                            plan_id=req.plan.meta.plan_id,
                            spec=req.spec,
                            task_titles=[t.title for t in req.plan.dag.tasks],
                            public_origin=settings.public_origin,
                        )
                        pr_url = await push_branch_and_open_pr(
                            workspace=workspace,
                            repo_url=repo_record.url,
                            branch_name=branch,
                            pr_title=title,
                            pr_body=body,
                            github_token=token,
                            target_branch=req.pr_target_branch,
                            draft=req.pr_draft,
                        )
                        final = final.model_copy(update={"pr_url": pr_url})
                        log.info("job.pr.opened", job_id=job_id, pr_url=pr_url)
                    except GitHubError as e:
                        log.warning("job.pr.failed", job_id=job_id, error=str(e))

            await entry.finish(final)
        except Exception as exc:
            bad = entry.job.model_copy(deep=True)
            bad.status = JobStatus.FAILED
            bad.error = f"{type(exc).__name__}: {exc}"
            bad.finished_at = datetime.now(UTC)
            await entry.finish(bad)
            log.error("job.async.error", job_id=job_id, error=str(exc))
        finally:
            log.info("job.async.done", job_id=job_id)

    background_tasks.add_task(run_bg)

    return {"job_id": job_id, "plan_id": req.plan.meta.plan_id}


# ---------------------------------------------------------------------------
# Retry a failed task (re-runs the task + any of its skipped dependents)
# ---------------------------------------------------------------------------


class RetryTaskRequest(BaseModel):
    new_agent_id: str | None = None
    include_error: bool = True
    provider_override: str | None = None
    model_override: str | None = None


@router.post("/{job_id}/tasks/{task_id}/retry", status_code=202)
async def retry_task(
    job_id: str,
    task_id: str,
    req: RetryTaskRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    provider_registry: ProviderRegistry = Depends(get_provider_registry),
    ctx: AuthContext = Depends(get_auth_context),
) -> dict:
    settings = get_settings()
    registry = request.app.state.agent_registry

    entry = _store_mod.get_entry(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")
    if entry.plan is None:
        raise HTTPException(
            status_code=400, detail="cannot retry: original plan not retained for this job"
        )
    if task_id not in entry.job.tasks:
        raise HTTPException(
            status_code=404, detail=f"task {task_id!r} not found in job"
        )
    # Bind locally so mypy can narrow Plan|None → Plan across the
    # background-task closure below.
    plan = entry.plan

    # Build the same tool registry shape as the original run. We don't know the
    # original repo_id from the stored job, so we use the default (no code_search).
    tools = _build_tools(None)
    runtime = AgentRuntime(client=provider_registry, tools=tools)
    orchestrator = Orchestrator(
        runtime=runtime,
        agents=registry,
        sandbox_mode=settings.sandbox_mode,
        sandbox_image=settings.sandbox_image,
        on_agent_invocation=_observability_counters.record_agent_invocation,
    )
    workspace = settings.jobs_dir / job_id

    # Build per-task override maps from the request flags.
    provider_overrides: dict[str, str] = {}
    model_overrides: dict[str, str] = {}
    effective_agent_id = req.new_agent_id or entry.job.tasks[task_id].agent_id
    if req.provider_override:
        provider_overrides[effective_agent_id] = req.provider_override
    if req.model_override:
        model_overrides[effective_agent_id] = req.model_override

    async def run_bg() -> None:
        async def on_event(snapshot: JobRun) -> None:
            await entry.push(snapshot)

        log.info(
            "job.retry.start",
            job_id=job_id,
            task_id=task_id,
            new_agent_id=req.new_agent_id,
            include_error=req.include_error,
        )
        try:
            final = await orchestrator.retry_task(
                entry.job,
                plan,
                task_id,
                spec=entry.spec,
                workspace=workspace,
                on_event=on_event,
                new_agent_id=req.new_agent_id,
                include_error=req.include_error,
                agent_provider_overrides=provider_overrides or None,
                agent_model_overrides=model_overrides or None,
            )
            await entry.finish(final)
            log.info(
                "job.retry.finish",
                job_id=job_id,
                task_id=task_id,
                status=final.status.value,
            )
        except Exception as e:
            log.exception("job.retry.error", job_id=job_id, task_id=task_id)
            failed = entry.job.model_copy(
                update={
                    "status": JobStatus.FAILED,
                    "error": f"retry failed: {type(e).__name__}: {e}",
                    "finished_at": datetime.now(UTC),
                }
            )
            await entry.finish(failed)

    background_tasks.add_task(run_bg)
    return {"job_id": job_id, "task_id": task_id}


@router.post(
    "/from-prompt",
    status_code=202,
    dependencies=[Depends(make_ip_rate_limit_dep(JOBS_FROM_PROMPT_LIMITER))],
)
async def from_prompt(
    req: FromPromptRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    provider_registry: ProviderRegistry = Depends(get_provider_registry),
    ctx: AuthContext = Depends(get_auth_context),
) -> dict:
    """End-to-end pipeline: prompt → architect → planner → orchestrator.

    Returns immediately with the job_id; progress streams via
    /jobs/{id}/events the same as a normal async job. Used by the
    `@swarm`-mention webhook handler and any client that wants the
    one-shot path instead of the step-by-step flow.
    """
    settings = get_settings()

    async def _run() -> None:
        await _auto_pipeline.run_full_pipeline(
            request=request,
            provider_registry=provider_registry,
            settings=settings,
            workspace_id=ctx.workspace_id,
            prompt=req.prompt,
        )

    # The pipeline creates its own job entry; we just kick off the work.
    background_tasks.add_task(_run)
    return {"status": "accepted", "workspace_id": ctx.workspace_id}


@router.get("", response_model=list[JobRun])
async def list_jobs(
    ctx: AuthContext = Depends(get_auth_context),
) -> list[JobRun]:
    entries = await _store_mod.list_entries(workspace_id=ctx.workspace_id)
    return [e.job for e in sorted(entries, key=lambda e: e.job.started_at, reverse=True)]


@router.get("/{job_id}", response_model=JobRun)
async def get_job(
    job_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> JobRun:
    entry = _store_mod.get_entry(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")
    return entry.job


@router.get("/{job_id}/events")
async def stream_job_events(
    job_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> StreamingResponse:
    entry = _store_mod.get_entry(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")

    async def event_stream() -> AsyncIterator[str]:
        idx = 0
        while True:
            # Yield all buffered events since last check.
            while idx < len(entry.events):
                yield f"data: {entry.events[idx]}\n\n"
                idx += 1

            if entry.done:
                # Send the definitive final state and close.
                yield f"data: {entry.job.model_dump_json()}\n\n"
                break

            await asyncio.sleep(0.05)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{job_id}/spec", response_class=Response)
async def get_job_spec(
    job_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> Response:
    """Return the architect-generated spec markdown for a job.

    Persisted on the JobRecord since Phase A2. Useful for post-mortems
    of failed auto-pipeline runs and for the future "Spec / Plan /
    Execution" tabs on /app/jobs/<id>.
    """
    entry = await _store_mod.get_entry_async(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")
    if not entry.spec:
        raise HTTPException(
            status_code=404,
            detail="no spec persisted for this job (started before A2 or pipeline failed before architect ran)",
        )
    return Response(content=entry.spec, media_type="text/markdown; charset=utf-8")


@router.get("/{job_id}/plan", response_model=Plan)
async def get_job_plan(
    job_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> Plan:
    """Return the validated `Plan` (DAG + metadata) the job ran against.

    Returns 404 when no plan was persisted (e.g. legacy /jobs/run calls
    that didn't capture it, or pipeline failures before validation).
    """
    entry = await _store_mod.get_entry_async(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")
    if entry.plan is None:
        raise HTTPException(
            status_code=404,
            detail="no plan persisted for this job",
        )
    return entry.plan


@router.get("/{job_id}/download")
async def download_job(
    job_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> Response:
    entry = _store_mod.get_entry(job_id, workspace_id=ctx.workspace_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"job {job_id!r} not found")
    if not entry.done:
        raise HTTPException(status_code=409, detail="job has not finished yet")

    workspace_str = entry.job.workspace
    if not workspace_str:
        raise HTTPException(status_code=404, detail="workspace path not available")

    workspace = Path(workspace_str)
    if not workspace.exists():
        raise HTTPException(status_code=404, detail="workspace directory not found")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(workspace.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(workspace))
    buf.seek(0)

    return Response(
        content=buf.read(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="job-{job_id}.zip"',
        },
    )
