"""Normalized chat protocol for tool-use (multi-turn with function calling).

All providers implement `ChatClient` so that `AgentRuntime` can route to
Anthropic, OpenAI, or Ollama based on each agent's `model.provider` field.
Messages are kept in Anthropic internal format; providers translate to their
wire format internally.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class ChatContentBlock:
    type: str  # "text" | "tool_use"
    text: str = ""
    id: str = ""
    name: str = ""
    input: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatResponse:
    content: list[ChatContentBlock]
    stop_reason: str  # "end_turn" | "tool_use" | "max_tokens"


@runtime_checkable
class ChatClient(Protocol):
    """Normalized interface for LLM tool-use (multi-turn with function calling).

    Messages are passed in Anthropic internal format; providers translate
    to their wire format internally.
    """

    async def create(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float | None,
        max_tokens: int,
    ) -> ChatResponse: ...
