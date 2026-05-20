"""Tools the agent runtime exposes to LLMs.

A `Tool` is a name + JSON-schema input + async `execute(params, context)`.
Each agent declares which tools it wants in its YAML; the runtime resolves
them from a `ToolRegistry` and passes the matching schemas to Anthropic's
tool-use API. Tool execution is sandboxed by `ToolContext.workspace` —
every file path is resolved relative to that root and checked for escape.

Phase 1 B1 ships file tools. Phase 1 B2 adds shell tools (execute_shell,
run_tests) — safe in Docker sandbox, usable with SANDBOX_MODE=direct for
local dev.

Phase 3 adds `CodeSearchTool` for searching ingested codebases. It is NOT
auto-registered in `default_registry()` because it requires a `repo_id`
at runtime; callers must instantiate and register it explicitly.
"""

from .base import Tool, ToolContext
from .code_search import CodeSearchTool
from .files import ListFiles, ReadFile, WriteFile
from .registry import ToolRegistry, default_registry
from .shell import ExecuteShell, RunTests

__all__ = [
    "CodeSearchTool",
    "ExecuteShell",
    "ListFiles",
    "ReadFile",
    "RunTests",
    "Tool",
    "ToolContext",
    "ToolRegistry",
    "WriteFile",
    "default_registry",
]
