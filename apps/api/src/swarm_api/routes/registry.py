"""Community registry API endpoints.

- ``GET  /registry``           — fetch agent index from the configured registry URL
- ``POST /registry/install``   — download + install an agent by id
- ``GET  /registry/installed`` — list locally installed community agents
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..config import get_settings
from ..logging import get_logger

router = APIRouter(prefix="/registry", tags=["registry"])
log = get_logger(__name__)


def _builtin_registry_index(request: Request) -> dict[str, Any]:
    """Return builtin agents formatted as a registry index (fallback when remote unavailable)."""
    registry = getattr(request.app.state, "agent_registry", None)
    if not registry:
        return {"version": "builtin", "agents": []}
    agents = []
    for agent in registry.list():
        agents.append(
            {
                "id": agent.id,
                "name": agent.name,
                "description": agent.description,
                "version": agent.version,
                "author": "builtin",
                "tags": agent.tags,
                "cost_tier": agent.cost_tier,
                "yaml_url": None,
                "prompt_urls": None,
                "installed": True,
            }
        )
    return {"version": "builtin", "agents": agents}

# ---------------------------------------------------------------------------
# In-memory cache (60 s TTL)
# ---------------------------------------------------------------------------

_CACHE: dict[str, Any] = {"data": None, "fetched_at": None}
_CACHE_TTL = timedelta(seconds=60)
_CACHE_LOCK: asyncio.Lock | None = None


def _get_lock() -> asyncio.Lock:
    global _CACHE_LOCK
    if _CACHE_LOCK is None:
        _CACHE_LOCK = asyncio.Lock()
    return _CACHE_LOCK


# ---------------------------------------------------------------------------
# Mockable fetch helper (patched in tests)
# ---------------------------------------------------------------------------


async def _fetch_registry_index() -> dict[str, Any]:
    """Fetch (and cache) the registry index from settings.registry_url."""
    now = datetime.now(UTC)
    if (
        _CACHE["data"] is not None
        and _CACHE["fetched_at"] is not None
        and now - _CACHE["fetched_at"] < _CACHE_TTL
    ):
        return _CACHE["data"]

    async with _get_lock():
        # Double-check after acquiring lock.
        now = datetime.now(UTC)
        if (
            _CACHE["data"] is not None
            and _CACHE["fetched_at"] is not None
            and now - _CACHE["fetched_at"] < _CACHE_TTL
        ):
            return _CACHE["data"]

        settings = get_settings()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(settings.registry_url)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Failed to fetch registry from {settings.registry_url}: {exc}",
            ) from exc

        _CACHE["data"] = data
        _CACHE["fetched_at"] = datetime.now(UTC)
        return data


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class InstallRequest(BaseModel):
    agent_id: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("")
async def get_registry(request: Request) -> dict[str, Any]:
    """Return the community agent index, falling back to builtin agents when remote is unreachable."""
    try:
        index = await _fetch_registry_index()
    except HTTPException:
        log.warning("registry.fetch.failed", fallback="builtins")
        return _builtin_registry_index(request)

    if not index.get("agents"):
        return _builtin_registry_index(request)

    return index


@router.post("/install")
async def install_agent(body: InstallRequest, request: Request) -> dict[str, Any]:
    """Download and install a community agent by id."""
    settings = get_settings()
    index = await _fetch_registry_index()

    agents: list[dict[str, Any]] = index.get("agents", [])
    entry = next((a for a in agents if a["id"] == body.agent_id), None)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail=f"Agent '{body.agent_id}' not found in registry",
        )

    agent_dir = settings.agents_dir.parent / "community" / body.agent_id
    agent_dir.mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Download YAML definition
        yaml_url: str = entry.get("yaml_url", "")
        if not yaml_url:
            raise HTTPException(
                status_code=502,
                detail=f"Registry entry for '{body.agent_id}' has no yaml_url",
            )
        try:
            yaml_resp = await client.get(yaml_url)
            yaml_resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Failed to download agent YAML from {yaml_url}: {exc}",
            ) from exc

        yaml_path = agent_dir / f"{body.agent_id}.yaml"
        yaml_path.write_bytes(yaml_resp.content)
        log.info("registry.install.yaml", agent_id=body.agent_id, path=str(yaml_path))

        # Download prompt files
        prompt_urls: dict[str, str] = entry.get("prompt_urls", {})
        prompts_dir = agent_dir / "prompts"
        if prompt_urls:
            prompts_dir.mkdir(exist_ok=True)
        for prompt_key, prompt_url in prompt_urls.items():
            try:
                p_resp = await client.get(prompt_url)
                p_resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise HTTPException(
                    status_code=502,
                    detail=f"Failed to download prompt '{prompt_key}' from {prompt_url}: {exc}",
                ) from exc
            p_path = prompts_dir / f"{body.agent_id}.{prompt_key}.md"
            p_path.write_bytes(p_resp.content)
            log.info(
                "registry.install.prompt",
                agent_id=body.agent_id,
                key=prompt_key,
                path=str(p_path),
            )

    # Reload the agent registry to include the newly installed agent.
    try:
        from swarm_core.agents.loader import load_agents_dir

        new_registry = load_agents_dir(settings.agents_dir)
        # Also load community dir if it exists.
        community_dir = settings.agents_dir.parent / "community"
        if community_dir.exists():
            community_registry = load_agents_dir(community_dir)
            for agent in community_registry.list():
                # Register each community agent (skip duplicates silently).
                try:
                    source_path = community_registry.source(agent.id)
                    if source_path is None:
                        # Shouldn't happen — community_registry.list()
                        # returned this id — but mypy can't see that
                        # and a defensive skip is correct anyway.
                        continue
                    new_registry.add(agent, source=source_path)
                except Exception:
                    pass
        request.app.state.agent_registry = new_registry
        log.info("registry.install.reloaded", agent_id=body.agent_id)
    except Exception as exc:
        log.warning("registry.install.reload_failed", agent_id=body.agent_id, error=str(exc))

    return {
        "installed": True,
        "agent": entry,
        "path": str(agent_dir),
    }


@router.get("/installed")
async def list_installed() -> dict[str, Any]:
    """List locally installed community agents."""
    settings = get_settings()
    community_dir = settings.agents_dir.parent / "community"

    if not community_dir.exists():
        return {"agents": []}

    agents = []
    for yaml_file in sorted(community_dir.rglob("*.yaml")):
        agents.append(
            {
                "id": yaml_file.stem,
                "path": str(yaml_file),
            }
        )

    return {"agents": agents}
