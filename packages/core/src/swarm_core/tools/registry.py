"""Tool registry — resolves names to implementations and emits Anthropic schemas."""

from __future__ import annotations

from typing import Any

from .base import Tool
from .files import ListFiles, ReadFile, WriteFile
from .shell import ExecuteShell, RunTests


class ToolRegistry:
    """In-memory map of `tool name -> Tool instance`.

    Built once at process start (or per-job if a job needs custom tools).
    The runtime uses `anthropic_schemas([...])` to pin down exactly the
    tools an agent declared, in the order the agent declared them.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool {tool.name!r} is already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def anthropic_schemas(self, names: list[str]) -> list[dict[str, Any]]:
        """Return Anthropic-format tool schemas for the requested tool names.

        Tools listed by an agent that are not present in the registry are
        silently skipped. This allows optional runtime-injected tools (like
        ``code_search``) to be declared in agent YAML without causing errors
        when no repo is configured for a job.
        """
        result: list[dict[str, Any]] = []
        for n in names:
            tool = self._tools.get(n)
            if tool is None:
                continue
            result.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.input_schema,
                }
            )
        return result


def default_registry() -> ToolRegistry:
    """Build the Phase 1 default registry (file tools + shell tools)."""
    r = ToolRegistry()
    r.register(ReadFile())
    r.register(WriteFile())
    r.register(ListFiles())
    r.register(ExecuteShell())
    r.register(RunTests())
    return r
