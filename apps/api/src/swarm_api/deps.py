"""FastAPI dependency providers.

Keeping these in one place lets tests swap real Anthropic calls for a fake
via `app.dependency_overrides`.
"""

from __future__ import annotations

from anthropic import AsyncAnthropic
from fastapi import HTTPException
from swarm_core.providers import AnthropicProvider, Provider
from swarm_core.tools import ToolRegistry, default_registry

from .config import get_settings


def get_provider() -> Provider:
    """Return the configured single-turn LLM provider (used by /agents/run)."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise HTTPException(
            status_code=503,
            detail="ANTHROPIC_API_KEY is not configured.",
        )
    return AnthropicProvider(api_key=settings.anthropic_api_key)


def get_anthropic_client() -> AsyncAnthropic:
    """Return the AsyncAnthropic client used by the tool-using runtime.

    Separate from `get_provider` because the runtime needs the structured
    `messages.create` API (tool_use blocks), not the streaming text helper.
    """
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise HTTPException(
            status_code=503,
            detail="ANTHROPIC_API_KEY is not configured.",
        )
    return AsyncAnthropic(api_key=settings.anthropic_api_key)


def get_tool_registry() -> ToolRegistry:
    """Return the default tool registry. A new instance per request is fine —
    `default_registry()` is cheap and tools are stateless."""
    return default_registry()
