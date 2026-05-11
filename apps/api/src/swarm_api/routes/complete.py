"""Generic streaming completion endpoint.

This is a Phase 0 scaffold: it calls the Anthropic provider directly with a
single user message. Once the architect agent (deliverable 7) lands, the UI
will move to `/agents/architect/run` and this endpoint will likely become an
internal-only debug surface.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from swarm_core.providers.anthropic import AnthropicProvider

from ..config import get_settings
from ..logging import get_logger

router = APIRouter(tags=["complete"])
log = get_logger(__name__)


class CompleteRequest(BaseModel):
    prompt: str = Field(min_length=1)
    model: str = "claude-opus-4-7"
    system: str | None = None
    max_tokens: int = Field(default=4096, ge=1, le=64000)


@router.post("/complete")
async def complete(req: CompleteRequest) -> StreamingResponse:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise HTTPException(
            status_code=503,
            detail="ANTHROPIC_API_KEY is not configured.",
        )

    provider = AnthropicProvider(api_key=settings.anthropic_api_key)
    messages = [{"role": "user", "content": req.prompt}]
    log.info("complete.start", model=req.model, prompt_len=len(req.prompt))

    async def stream():
        async for chunk in provider.complete(
            messages=messages,
            model=req.model,
            system=req.system,
            max_tokens=req.max_tokens,
        ):
            yield chunk

    return StreamingResponse(stream(), media_type="text/plain; charset=utf-8")
