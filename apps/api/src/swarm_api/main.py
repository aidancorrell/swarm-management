"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from swarm_core.agents.loader import load_agents_dir

from .config import get_settings
from .logging import configure_logging, get_logger
from .routes import agents, estimate, health, jobs, plans


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    log = get_logger(__name__)

    registry = load_agents_dir(settings.agents_dir)
    app.state.agent_registry = registry
    log.info(
        "agents.loaded",
        count=len(registry),
        agents_dir=str(settings.agents_dir),
        ids=[a.id for a in registry.list()],
    )

    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json=settings.log_json)

    app = FastAPI(
        title="Swarm API",
        version="0.0.1",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(agents.router)
    app.include_router(plans.router)
    app.include_router(jobs.router)
    app.include_router(estimate.router)

    return app


app = create_app()
