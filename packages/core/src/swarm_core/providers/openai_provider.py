"""OpenAI provider — streaming text + tool-use chat client."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

from openai import AsyncOpenAI

from .base import Message
from .chat import ChatContentBlock, ChatResponse


class OpenAIProvider:
    """Streaming text provider for OpenAI."""

    def __init__(self, api_key: str, base_url: str | None = None):
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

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
        oai_messages: list[dict[str, Any]] = []
        if system:
            oai_messages.append({"role": "system", "content": system})
        oai_messages.extend(messages)  # type: ignore[arg-type]

        create_kwargs: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if temperature is not None:
            create_kwargs["temperature"] = temperature

        stream = await self._client.chat.completions.create(**create_kwargs)
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class OpenAIChatClient:
    """Tool-use chat client for OpenAI."""

    def __init__(self, api_key: str, base_url: str | None = None):
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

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
        oai_messages = _anthropic_to_openai_messages(system, messages)

        oai_tools = None
        if tools:
            oai_tools = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t.get("description", ""),
                        "parameters": t.get("input_schema", {}),
                    },
                }
                for t in tools
            ]

        kwargs: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "max_tokens": max_tokens,
        }
        if oai_tools:
            kwargs["tools"] = oai_tools
        if temperature is not None:
            kwargs["temperature"] = temperature

        resp = await self._client.chat.completions.create(**kwargs)
        return _openai_to_chat_response(resp)


def _anthropic_to_openai_messages(
    system: str, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Translate Anthropic-format messages to OpenAI format."""
    result: list[dict[str, Any]] = [{"role": "system", "content": system}]

    for m in messages:
        role = m["role"]
        content = m.get("content")

        if role == "user":
            if isinstance(content, str):
                result.append({"role": "user", "content": content})
            elif isinstance(content, list):
                # Tool results → multiple tool messages
                for item in content:
                    if item.get("type") == "tool_result":
                        result.append({
                            "role": "tool",
                            "tool_call_id": item.get("tool_use_id", ""),
                            "content": str(item.get("content", "")),
                        })

        elif role == "assistant":
            if isinstance(content, str):
                result.append({"role": "assistant", "content": content})
            elif isinstance(content, list):
                text_parts: list[str] = []
                tool_calls: list[dict[str, Any]] = []
                for block in content:
                    if block.get("type") == "text":
                        text_parts.append(block.get("text", ""))
                    elif block.get("type") == "tool_use":
                        tool_calls.append({
                            "id": block.get("id", ""),
                            "type": "function",
                            "function": {
                                "name": block.get("name", ""),
                                "arguments": json.dumps(block.get("input", {})),
                            },
                        })
                msg: dict[str, Any] = {
                    "role": "assistant",
                    "content": "".join(text_parts) or None,
                }
                if tool_calls:
                    msg["tool_calls"] = tool_calls
                result.append(msg)

    return result


def _openai_to_chat_response(resp: Any) -> ChatResponse:
    """Translate OpenAI response to normalized ChatResponse."""
    choice = resp.choices[0]
    message = choice.message
    finish_reason = choice.finish_reason

    blocks: list[ChatContentBlock] = []
    if message.content:
        blocks.append(ChatContentBlock(type="text", text=message.content))

    if message.tool_calls:
        for tc in message.tool_calls:
            try:
                inp = json.loads(tc.function.arguments)
            except (json.JSONDecodeError, AttributeError):
                inp = {}
            blocks.append(ChatContentBlock(
                type="tool_use",
                id=tc.id or "",
                name=tc.function.name or "",
                input=inp,
            ))

    stop_reason = "tool_use" if finish_reason == "tool_calls" else "end_turn"
    return ChatResponse(content=blocks, stop_reason=stop_reason)
