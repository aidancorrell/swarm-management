"""Agent inspection + execution endpoints.

- ``GET /agents`` — list loaded agent definitions (powers the spidergraph UI).
- ``GET /agents/{id}`` — fetch a single definition.
- ``POST /agents/{id}/run`` — stream a completion using the agent's system
  prompt and model settings.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from swarm_core.agents import AgentRegistry
from swarm_core.providers import ProviderRegistry

from ..deps import get_provider_registry
from ..logging import get_logger

router = APIRouter(prefix="/agents", tags=["agents"])
log = get_logger(__name__)


class AgentRunRequest(BaseModel):
    prompt: str = Field(min_length=1)
    max_tokens: int = Field(default=8192, ge=1, le=64000)


def _registry(request: Request) -> AgentRegistry:
    return request.app.state.agent_registry


@router.get("")
async def list_agents(request: Request) -> list[dict]:
    return [a.model_dump(mode="json") for a in _registry(request).list()]


@router.get("/{agent_id}")
async def get_agent(agent_id: str, request: Request) -> dict:
    agent = _registry(request).get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    return agent.model_dump(mode="json")


@router.post("/{agent_id}/run")
async def run_agent(
    agent_id: str,
    req: AgentRunRequest,
    request: Request,
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> StreamingResponse:
    agent_registry = _registry(request)
    agent = agent_registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")

    source = agent_registry.source(agent_id)
    # Registry guarantees source is set for every loaded agent.
    assert source is not None
    system_prompt = (source.parent / agent.system_prompt_path).resolve().read_text(
        encoding="utf-8"
    )

    provider = registry.get_streaming(agent.model.provider or "anthropic")

    log.info(
        "agent.run.start",
        agent_id=agent_id,
        model=agent.model.preferred,
        prompt_len=len(req.prompt),
    )

    extra: dict = {}
    if agent.model.temperature is not None:
        extra["temperature"] = agent.model.temperature

    async def stream() -> AsyncIterator[str]:
        async for chunk in provider.complete(
            messages=[{"role": "user", "content": req.prompt}],
            model=agent.model.preferred,
            system=system_prompt,
            max_tokens=req.max_tokens,
            **extra,
        ):
            yield chunk

    return StreamingResponse(stream(), media_type="text/plain; charset=utf-8")
