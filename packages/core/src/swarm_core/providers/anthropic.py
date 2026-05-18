"""Anthropic provider.

Wraps the official `anthropic` SDK and exposes the unified `complete` streaming
interface defined in `providers.base`, plus `AnthropicChatClient` for the
normalized tool-use protocol.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any

from anthropic import AsyncAnthropic

from .base import Message
from .chat import ChatContentBlock, ChatResponse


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
        api_key: str = "",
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
        temperature: float | None = None,
        **kwargs: object,
    ) -> AsyncIterator[str]:
        """Stream a completion from Anthropic.

        Yields text deltas. Raises on API errors — the caller is responsible
        for surfacing them to the user.
        """
        request_kwargs: dict = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": list(messages),
            **kwargs,
        }
        if system is not None:
            request_kwargs["system"] = system
        if temperature is not None:
            request_kwargs["temperature"] = temperature

        async with self._client.messages.stream(**request_kwargs) as stream:
            async for text in stream.text_stream:
                yield text


class AnthropicChatClient:
    """Implements ChatClient for Anthropic's messages API."""

    def __init__(self, api_key: str = "", *, client: AsyncAnthropic | None = None):
        self._client = client or AsyncAnthropic(api_key=api_key)

    async def create(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float | None,
        max_tokens: int,
    ) -> ChatResponse:
        kwargs: dict[str, Any] = {
            "model": model,
            "system": system,
            "messages": messages,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
        if temperature is not None:
            kwargs["temperature"] = temperature

        resp = await self._client.messages.create(**kwargs)

        blocks: list[ChatContentBlock] = []
        for b in resp.content or []:
            btype = getattr(b, "type", b.get("type", "") if isinstance(b, dict) else "")
            if btype == "text":
                blocks.append(ChatContentBlock(type="text", text=getattr(b, "text", "") or ""))
            elif btype == "tool_use":
                blocks.append(ChatContentBlock(
                    type="tool_use",
                    id=getattr(b, "id", "") or "",
                    name=getattr(b, "name", "") or "",
                    input=dict(getattr(b, "input", {}) or {}),
                ))

        return ChatResponse(
            content=blocks,
            stop_reason=str(getattr(resp, "stop_reason", "end_turn") or "end_turn"),
        )
