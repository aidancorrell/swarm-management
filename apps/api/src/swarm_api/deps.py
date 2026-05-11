"""FastAPI dependency providers.

Keeping these in one place lets tests swap real Anthropic calls for a fake
via `app.dependency_overrides[get_provider]`.
"""

from __future__ import annotations

from fastapi import HTTPException
from swarm_core.providers import AnthropicProvider, Provider

from .config import get_settings


def get_provider() -> Provider:
    """Return the configured LLM provider.

    Phase 0 ships Anthropic only. Phase 2 expands this to pick a provider
    based on the agent's `model.provider` (or an inference from model id).
    """
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise HTTPException(
            status_code=503,
            detail="ANTHROPIC_API_KEY is not configured.",
        )
    return AnthropicProvider(api_key=settings.anthropic_api_key)
