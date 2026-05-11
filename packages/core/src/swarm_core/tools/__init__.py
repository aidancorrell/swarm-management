"""Tools the agent runtime exposes to LLMs.

A `Tool` is a name + JSON-schema input + async `execute(params, context)`.
Each agent declares which tools it wants in its YAML; the runtime resolves
them from a `ToolRegistry` and passes the matching schemas to Anthropic's
tool-use API. Tool execution is sandboxed by `ToolContext.workspace` —
every file path is resolved relative to that root and checked for escape.

Phase 1 B1 ships file tools only. Shell tools land with the Docker sandbox.
"""

from .base import Tool, ToolContext
from .files import ListFiles, ReadFile, WriteFile
from .registry import ToolRegistry, default_registry

__all__ = [
    "ListFiles",
    "ReadFile",
    "Tool",
    "ToolContext",
    "ToolRegistry",
    "WriteFile",
    "default_registry",
]
