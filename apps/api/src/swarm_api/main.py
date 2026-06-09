"""FastAPI application factory."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from swarm_core.agents.loader import load_agents_dir
from swarm_core.runs import JobRun, JobStatus, TaskStatus

from . import repo_store as _repo_store_mod
from . import store as _store_mod
from .config import assert_auth_secret_is_real, get_settings
from .db import Base, ensure_solo_tenancy, make_engine, make_session_factory
from .logging import configure_logging, get_logger
from .middleware import ApiKeyMiddleware, BodySizeLimitMiddleware
from .observability import RequestIdMiddleware, init_sentry
from .routes import (
    agents,
    estimate,
    github,
    health,
    jobs,
    me,
    plans,
    provision,
    registry,
    repos,
    secrets,
)
from .store import JobEntry
from .workspace_cleanup import run_periodic_cleanup


async def _resume_incomplete_jobs(app: FastAPI) -> None:
    """Re-run any jobs that were in-flight when the API last stopped."""
    log = get_logger(__name__)
    from swarm_core.orchestrator import Orchestrator
    from swarm_core.runtime import AgentRuntime
    from swarm_core.tools import default_registry

    from .deps import build_provider_registry

    settings = get_settings()
    incomplete = await _store_mod.load_incomplete_jobs()
    if not incomplete:
        return

    log.info("resume.jobs.found", count=len(incomplete))

    for entry in incomplete:
        if entry.plan is None:
            log.warning("resume.skip.no_plan", job_id=entry.job.job_id)
            entry.job.status = JobStatus.FAILED
            entry.job.error = "cannot resume: plan not stored"
            entry.job.finished_at = datetime.now(UTC)
            await entry.finish(entry.job)
            continue

        # Reset RUNNING tasks to FAILED (they were interrupted mid-execution).
        for tr in entry.job.tasks.values():
            if tr.status == TaskStatus.RUNNING:
                tr.status = TaskStatus.FAILED
                tr.error = "interrupted by restart"
                tr.finished_at = datetime.now(UTC)

        pending = [t for t in entry.job.tasks.values() if t.status == TaskStatus.PENDING]
        if not pending:
            any_failed = any(
                t.status in {TaskStatus.FAILED, TaskStatus.SKIPPED}
                for t in entry.job.tasks.values()
            )
            entry.job.status = JobStatus.FAILED if any_failed else JobStatus.COMPLETED
            entry.job.finished_at = datetime.now(UTC)
            await entry.finish(entry.job)
            log.info("resume.job.no_pending", job_id=entry.job.job_id, status=entry.job.status)
            continue

        log.info("resume.job.rerun", job_id=entry.job.job_id, pending=len(pending))

        async def _rerun(ent: JobEntry = entry) -> None:
            try:
                # Build the same provider registry the request path uses
                # so resumed jobs honor multi-provider routing. Previously
                # this passed a raw AsyncAnthropic which silently broke
                # any job whose plan targeted a non-Anthropic agent.
                provider_registry = build_provider_registry()
                tools = default_registry()
                runtime = AgentRuntime(client=provider_registry, tools=tools)
                from .observability import counters as _obs_counters

                orchestrator = Orchestrator(
                    runtime=runtime,
                    agents=app.state.agent_registry,
                    sandbox_mode=settings.sandbox_mode,
                    sandbox_image=settings.sandbox_image,
                    on_agent_invocation=_obs_counters.record_agent_invocation,
                )
                workspace = settings.jobs_dir / ent.job.job_id

                # The outer loop already returned early when ent.plan
                # was None; re-assert so mypy can narrow across this
                # closure boundary.
                assert ent.plan is not None
                ent_plan = ent.plan

                async def on_event(snapshot: JobRun) -> None:
                    await ent.push(snapshot)

                final = await orchestrator.run(
                    ent_plan,
                    spec=ent.spec,
                    workspace=workspace,
                    job_id=ent.job.job_id,
                    on_event=on_event,
                )
                await ent.finish(final)
            except Exception as exc:
                get_logger(__name__).error(
                    "resume.job.error", job_id=ent.job.job_id, error=str(exc)
                )

        task = asyncio.create_task(_rerun())
        task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    log = get_logger(__name__)

    # DB setup. SQLite (tests, local quick-start) uses create_all directly —
    # Alembic on SQLite is brittle because most ALTERs are unsupported.
    # Postgres expects `alembic upgrade head` to have been run; create_all is
    # not invoked there so a missing migration surfaces loudly instead of
    # quietly drifting from the migration history.
    engine = make_engine()
    session_factory = make_session_factory(engine)

    db_url = str(settings.database_url)
    is_sqlite = "sqlite" in db_url

    if not is_sqlite:
        try:
            async with engine.begin() as conn:
                await conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        except Exception as _ext_err:
            log.warning("pgvector.extension.skip", error=str(_ext_err))

    if is_sqlite:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    # Postgres gets the solo seed from migration 0002; SQLite gets it here.
    await ensure_solo_tenancy(session_factory)

    app.state.session_factory = session_factory
    _store_mod.init_store(engine, session_factory)
    _repo_store_mod.init_repo_store(engine, session_factory)
    await _repo_store_mod.load_repos()
    log.info("db.ready", url=str(settings.database_url))

    registry = load_agents_dir(settings.agents_dir)
    app.state.agent_registry = registry
    log.info(
        "agents.loaded",
        count=len(registry),
        agents_dir=str(settings.agents_dir),
        ids=[a.id for a in registry.list()],
    )

    await _resume_incomplete_jobs(app)

    cleanup_stop = asyncio.Event()
    cleanup_task = asyncio.create_task(
        run_periodic_cleanup(
            settings.jobs_dir,
            session_factory,
            settings.jobs_ttl_hours,
            settings.workspace_cleanup_interval_seconds,
            cleanup_stop,
        )
    )

    yield

    cleanup_stop.set()
    try:
        await asyncio.wait_for(cleanup_task, timeout=2.0)
    except TimeoutError:
        cleanup_task.cancel()

    await engine.dispose()
    _repo_store_mod.clear_repo_store()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json=settings.log_json)

    # Multi-tenant mode is signalled by AUTH_SECRET being set. Refuse to
    # boot with a placeholder. Solo mode (empty secret) skips the check.
    # Matches the frontend P1.2 guard in apps/web/auth.ts.
    if settings.auth_secret:
        assert_auth_secret_is_real(settings.auth_secret)

    if init_sentry(settings.sentry_dsn, settings.sentry_environment):
        get_logger(__name__).info(
            "sentry.enabled", environment=settings.sentry_environment
        )

    app = FastAPI(
        title="Swarm API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(ApiKeyMiddleware)
    # BodySizeLimit fires before ApiKey so we don't even waste a JWT
    # decode on a payload we'll refuse anyway. Starlette runs middlewares
    # in *reverse* registration order, so this `add_middleware` call
    # needs to come AFTER ApiKey (it lands outside, hitting first).
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestIdMiddleware)

    app.include_router(health.router)
    app.include_router(agents.router)
    app.include_router(plans.router)
    app.include_router(jobs.router)
    app.include_router(estimate.router)
    app.include_router(repos.router)
    app.include_router(registry.router)
    app.include_router(secrets.router)
    app.include_router(me.router)
    app.include_router(provision.router)
    app.include_router(github.router)

    return app


app = create_app()
