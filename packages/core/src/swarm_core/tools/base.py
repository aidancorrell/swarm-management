"""Tool protocol + execution context."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class ToolContext:
    """Where this tool call is happening.

    `workspace` is the absolute path of the per-job sandbox directory; every
    file-touching tool must resolve paths relative to it and refuse paths
    that escape it (via `..` or absolute paths). `agent_id` and `task_id`
    are for logging and audit.
    """

    workspace: Path
    agent_id: str
    task_id: str


@runtime_checkable
class Tool(Protocol):
    """Minimal tool contract.

    Implementations expose a stable `name`, a short `description` for the
    LLM, an Anthropic-compatible `input_schema` (JSON Schema), and an async
    `execute` that returns the string result the model will see as a
    `tool_result`. Raise on programmer errors; return a "ERROR: ..." string
    on expected runtime failures so the agent can recover.
    """

    name: str
    description: str
    input_schema: dict[str, Any]

    async def execute(self, params: dict[str, Any], context: ToolContext) -> str:
        ...
