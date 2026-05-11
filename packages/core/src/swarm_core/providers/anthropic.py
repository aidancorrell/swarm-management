"""Anthropic provider.

Wraps the official `anthropic` SDK and exposes the unified `complete` streaming
interface defined in `providers.base`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence

from anthropic import AsyncAnthropic

from .base import Message


class AnthropicProvider:
    """Streaming Anthropic provider.

    Parameters
    ----------
    api_key:
        Anthropic API key. Required.
    client:
        Optional pre-built `AsyncAnthropic` client (useful for tests).
    """

    def __init__(
        self,
        api_key: str,
        *,
        client: AsyncAnthropic | None = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("AnthropicProvider requires an api_key or a client")
        self._client = client or AsyncAnthropic(api_key=api_key)

    async def complete(
        self,
        messages: Sequence[Message],
        model: str,
        *,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 1.0,
        **kwargs: object,
    ) -> AsyncIterator[str]:
        """Stream a completion from Anthropic.

        Yields text deltas. Raises on API errors — the caller is responsible
        for surfacing them to the user.
        """
        request_kwargs: dict = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": list(messages),
            **kwargs,
        }
        if system is not None:
            request_kwargs["system"] = system

        async with self._client.messages.stream(**request_kwargs) as stream:
            async for text in stream.text_stream:
                yield text
