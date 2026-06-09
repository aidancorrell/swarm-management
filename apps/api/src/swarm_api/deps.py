"""FastAPI dependency providers — Phase 2 multi-provider.

Keeping these in one place lets tests swap real LLM calls for fakes via
`app.dependency_overrides`.
"""

from __future__ import annotations

from fastapi import HTTPException
from swarm_core.providers import (
    AnthropicChatClient,
    AnthropicProvider,
    GeminiChatClient,
    GeminiProvider,
    OllamaChatClient,
    OllamaProvider,
    OpenAIChatClient,
    OpenAIProvider,
    ProviderRegistry,
)
from swarm_core.tools import ToolRegistry, default_registry

from .config import get_settings


def build_provider_registry() -> ProviderRegistry:
    """Build a ProviderRegistry from current settings.

    Plain function (no HTTPException) so non-HTTP code paths — the
    job-resume hook at startup, the auto-pipeline, tests — can reuse
    it. The HTTP dependency below wraps this and translates an empty
    registry into a 503.
    """
    settings = get_settings()
    r = ProviderRegistry()

    if settings.anthropic_api_key:
        r.register(
            "anthropic",
            streaming=AnthropicProvider(api_key=settings.anthropic_api_key),
            chat=AnthropicChatClient(api_key=settings.anthropic_api_key),
        )

    if settings.openai_api_key:
        r.register(
            "openai",
            streaming=OpenAIProvider(api_key=settings.openai_api_key),
            chat=OpenAIChatClient(api_key=settings.openai_api_key),
        )

    if settings.ollama_base_url:
        r.register(
            "ollama",
            streaming=OllamaProvider(base_url=settings.ollama_base_url),
            chat=OllamaChatClient(base_url=settings.ollama_base_url),
        )

    if settings.google_api_key:
        r.register(
            "google",
            streaming=GeminiProvider(api_key=settings.google_api_key),
            chat=GeminiChatClient(api_key=settings.google_api_key),
        )

    return r


def get_provider_registry() -> ProviderRegistry:
    """FastAPI dependency: provider registry, with a 503 when empty."""
    r = build_provider_registry()
    if not (
        r.has_provider("anthropic")
        or r.has_provider("openai")
        or r.has_provider("ollama")
        or r.has_provider("google")
    ):
        raise HTTPException(
            status_code=503,
            detail=(
                "No LLM provider configured. "
                "Set ANTHROPIC_API_KEY, OPENAI_API_KEY, GOOGLE_API_KEY, or OLLAMA_BASE_URL."
            ),
        )

    return r


def get_tool_registry() -> ToolRegistry:
    """Return the default tool registry. A new instance per request is fine —
    `default_registry()` is cheap and tools are stateless."""
    return default_registry()
