"""Agent inspection endpoints.

Exposes the agent definitions loaded at app startup so the UI can render the
spidergraph / roster view. Running agents lands later (deliverable 7+).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
async def list_agents(request: Request) -> list[dict]:
    registry = request.app.state.agent_registry
    return [a.model_dump(mode="json") for a in registry.list()]


@router.get("/{agent_id}")
async def get_agent(agent_id: str, request: Request) -> dict:
    registry = request.app.state.agent_registry
    agent = registry.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    return agent.model_dump(mode="json")
