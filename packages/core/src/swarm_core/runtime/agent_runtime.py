"""The agent runtime: one task -> one or more LLM turns with tool execution.

The runtime is provider-agnostic: it accepts either a direct `ChatClient` or a
`ProviderRegistry` (which selects the appropriate client per agent's
`model.provider` field). Messages are kept in Anthropic internal format
throughout; each provider translates to its wire format internally.
"""

from __future__ import annotations

import copy
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from ..agents import AgentDefinition
from ..providers.chat import ChatClient, ChatContentBlock, ChatResponse
from ..providers.registry import ProviderRegistry
from ..runs import ToolCallRecord
from ..tools import ToolContext, ToolRegistry


@dataclass
class AgentRunResult:
    """The outcome of one task's run loop."""

    output: str
    iterations: int
    stop_reason: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)


class AgentRuntime:
    """Run a single agent on a single task, with its declared tools.

    Usage::

        runtime = AgentRuntime(client, registry)
        result = await runtime.run(
            agent, prompt="...", system_prompt="...", context=ctx
        )

    Tool calls are executed in the order the LLM emits them within a turn.
    The loop stops as soon as `stop_reason` is anything other than
    ``"tool_use"``, or after ``agent.max_iterations`` turns.
    """

    def __init__(
        self,
        client: ChatClient | ProviderRegistry,
        tools: ToolRegistry,
    ) -> None:
        self._client = client
        self._tools = tools

    def _get_chat_client(
        self, agent: AgentDefinition, provider_override: str | None = None
    ) -> ChatClient:
        if isinstance(self._client, ProviderRegistry):
            provider = provider_override or agent.model.provider or "anthropic"
            return self._client.get_chat(provider)
        return self._client  # Direct ChatClient

    async def run(
        self,
        agent: AgentDefinition,
        *,
        prompt: str,
        system_prompt: str,
        context: ToolContext,
        max_tokens: int = 8192,
        provider_override: str | None = None,
        model_override: str | None = None,
        on_tool_call: Callable[[str], Awaitable[None]] | None = None,
    ) -> AgentRunResult:
        chat_client = self._get_chat_client(agent, provider_override)
        schemas = self._tools.anthropic_schemas(agent.tools) if agent.tools else None

        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        records: list[ToolCallRecord] = []
        model = model_override or agent.model.preferred

        for i in range(agent.max_iterations):
            response: ChatResponse = await chat_client.create(
                model=model,
                system=system_prompt,
                messages=copy.deepcopy(messages),
                tools=schemas,
                temperature=agent.model.temperature,
                max_tokens=max_tokens,
            )

            stop_reason = response.stop_reason
            content_blocks = response.content

            # Preserve the full assistant turn in the messages list.
            messages.append({
                "role": "assistant",
                "content": [_block_to_dict(b) for b in content_blocks],
            })

            if stop_reason != "tool_use":
                text = _collect_text(content_blocks)
                return AgentRunResult(
                    output=text,
                    iterations=i + 1,
                    stop_reason=stop_reason,
                    tool_calls=records,
                )

            # Execute tool calls.
            tool_results: list[dict[str, Any]] = []
            for block in content_blocks:
                if block.type != "tool_use":
                    continue
                if on_tool_call is not None:
                    await on_tool_call(block.name)
                tool = self._tools.get(block.name)
                start = time.monotonic()
                if tool is None:
                    result = f"ERROR: unknown tool {block.name!r}"
                    error: str | None = f"unknown tool {block.name!r}"
                else:
                    try:
                        result = await tool.execute(dict(block.input), context)
                        error = None
                    except Exception as e:
                        result = f"ERROR: {type(e).__name__}: {e}"
                        error = str(e)
                duration_ms = int((time.monotonic() - start) * 1000)

                records.append(ToolCallRecord(
                    name=block.name,
                    input=dict(block.input),
                    output=result,
                    error=error,
                    duration_ms=duration_ms,
                ))
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

            messages.append({"role": "user", "content": tool_results})

        return AgentRunResult(
            output=_collect_text(content_blocks),
            iterations=agent.max_iterations,
            stop_reason="max_iterations",
            tool_calls=records,
        )


def _collect_text(blocks: list[ChatContentBlock]) -> str:
    return "".join(b.text for b in blocks if b.type == "text")


def _block_to_dict(block: ChatContentBlock) -> dict[str, Any]:
    if block.type == "text":
        return {"type": "text", "text": block.text}
    if block.type == "tool_use":
        return {
            "type": "tool_use",
            "id": block.id,
            "name": block.name,
            "input": block.input,
        }
    return {"type": block.type}
