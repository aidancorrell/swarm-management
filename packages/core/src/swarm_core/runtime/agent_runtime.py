"""The agent runtime: one task -> one or more LLM turns with tool execution.

Phase 1 B1 uses Anthropic's `messages.create` (non-streaming) so we can inspect
the structured response and route `tool_use` blocks back through the tool
registry. Streaming a partial-response view to the UI lands later — for B1
the orchestrator emits per-task events as each call completes.

The runtime is bound to Anthropic's API shape this phase. Phase 2 (multi-
provider) will introduce a provider-level `chat_with_tools` abstraction.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from ..agents import AgentDefinition
from ..runs import ToolCallRecord
from ..tools import ToolContext, ToolRegistry


@runtime_checkable
class AnthropicLike(Protocol):
    """Minimal interface for whatever provides `messages.create`.

    The real `anthropic.AsyncAnthropic` satisfies this. Tests pass a fake.
    Only `messages.create(...)` is used, and it must return an object with
    `.content` (a list of blocks) and `.stop_reason` (a string).
    """

    messages: Any


@dataclass
class AgentRunResult:
    """The outcome of one task's run loop."""

    output: str
    iterations: int
    stop_reason: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)


class AgentRuntime:
    """Run a single agent on a single task, with its declared tools.

    Usage:

        runtime = AgentRuntime(client, registry)
        result = await runtime.run(
            agent, prompt="...", system_prompt="...", context=ctx
        )

    Tool calls are executed in the order the LLM emits them within a turn.
    The loop stops as soon as `stop_reason` is anything other than
    `"tool_use"`, or after `agent.max_iterations` turns.
    """

    def __init__(self, client: AnthropicLike, tools: ToolRegistry) -> None:
        self._client = client
        self._tools = tools

    async def run(
        self,
        agent: AgentDefinition,
        *,
        prompt: str,
        system_prompt: str,
        context: ToolContext,
        max_tokens: int = 8192,
    ) -> AgentRunResult:
        schemas = (
            self._tools.anthropic_schemas(agent.tools) if agent.tools else None
        )
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": prompt},
        ]
        records: list[ToolCallRecord] = []

        for i in range(agent.max_iterations):
            create_kwargs: dict[str, Any] = {
                "model": agent.model.preferred,
                "max_tokens": max_tokens,
                "system": system_prompt,
                "messages": messages,
            }
            if schemas:
                create_kwargs["tools"] = schemas
            if agent.model.temperature is not None:
                create_kwargs["temperature"] = agent.model.temperature

            response = await self._client.messages.create(**create_kwargs)
            stop_reason = _attr(response, "stop_reason", "end_turn")
            content_blocks = list(_attr(response, "content", []) or [])

            # Preserve the assistant turn verbatim — Anthropic requires
            # the full content array (including tool_use blocks) when we
            # continue the conversation with tool_result messages.
            messages.append(
                {
                    "role": "assistant",
                    "content": [_block_to_dict(b) for b in content_blocks],
                }
            )

            if stop_reason != "tool_use":
                text = _collect_text(content_blocks)
                return AgentRunResult(
                    output=text,
                    iterations=i + 1,
                    stop_reason=stop_reason,
                    tool_calls=records,
                )

            tool_results: list[dict[str, Any]] = []
            for block in content_blocks:
                if _attr(block, "type", "") != "tool_use":
                    continue
                name = _attr(block, "name", "")
                inp = _attr(block, "input", {}) or {}
                tu_id = _attr(block, "id", "")
                tool = self._tools.get(name)
                start = time.monotonic()
                if tool is None:
                    result = f"ERROR: unknown tool {name!r}"
                    error: str | None = f"unknown tool {name!r}"
                else:
                    try:
                        result = await tool.execute(dict(inp), context)
                        error = None
                    except Exception as e:
                        result = f"ERROR: {type(e).__name__}: {e}"
                        error = str(e)
                duration_ms = int((time.monotonic() - start) * 1000)

                records.append(
                    ToolCallRecord(
                        name=name,
                        input=dict(inp),
                        output=result,
                        error=error,
                        duration_ms=duration_ms,
                    )
                )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu_id,
                        "content": result,
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        return AgentRunResult(
            output=_collect_text(content_blocks),
            iterations=agent.max_iterations,
            stop_reason="max_iterations",
            tool_calls=records,
        )


def _attr(obj: Any, name: str, default: Any) -> Any:
    """Read either an attribute (pydantic models) or a key (dicts)."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _collect_text(blocks: list[Any]) -> str:
    parts: list[str] = []
    for b in blocks:
        if _attr(b, "type", "") == "text":
            parts.append(_attr(b, "text", "") or "")
    return "".join(parts)


def _block_to_dict(block: Any) -> dict[str, Any]:
    """Best-effort conversion of an SDK block (or dict) to a serialisable dict."""
    if isinstance(block, dict):
        return dict(block)
    if hasattr(block, "model_dump"):
        return block.model_dump()  # type: ignore[no-any-return]
    btype = _attr(block, "type", "")
    if btype == "text":
        return {"type": "text", "text": _attr(block, "text", "")}
    if btype == "tool_use":
        return {
            "type": "tool_use",
            "id": _attr(block, "id", ""),
            "name": _attr(block, "name", ""),
            "input": _attr(block, "input", {}),
        }
    return {"type": btype}
