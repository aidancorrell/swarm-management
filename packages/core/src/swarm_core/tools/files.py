"""File tools — workspace-bounded read / write / list.

Every path is resolved relative to `ToolContext.workspace` and verified to
stay inside it. Absolute paths and `..` traversal raise `ValueError`, which
the runtime converts into an `ERROR: ...` string the model can react to.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import ToolContext


def _resolve_safe(workspace: Path, relpath: str) -> Path:
    """Resolve `relpath` against the workspace, refusing escapes.

    Returns the absolute, resolved path. Raises `ValueError` if `relpath` is
    absolute or resolves outside the workspace.
    """
    if not isinstance(relpath, str) or not relpath:
        raise ValueError("path must be a non-empty string")
    p = Path(relpath)
    if p.is_absolute():
        raise ValueError(f"path must be workspace-relative, got absolute: {relpath!r}")

    workspace_resolved = workspace.resolve()
    resolved = (workspace_resolved / p).resolve()
    try:
        resolved.relative_to(workspace_resolved)
    except ValueError as e:
        raise ValueError(
            f"path escapes workspace ({relpath!r} -> {resolved})"
        ) from e
    return resolved


class ReadFile:
    name = "read_file"
    description = (
        "Read the full contents of a UTF-8 text file in the workspace. "
        "Returns the file body, or an ERROR string if the path is missing."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012 — JSON Schema, deliberately shared
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Workspace-relative path to read.",
            }
        },
        "required": ["path"],
    }

    async def execute(
        self, params: dict[str, Any], context: ToolContext
    ) -> str:
        try:
            path = _resolve_safe(context.workspace, params["path"])
        except ValueError as e:
            return f"ERROR: {e}"
        if not path.exists():
            return f"ERROR: file not found: {params['path']}"
        if not path.is_file():
            return f"ERROR: not a regular file: {params['path']}"
        return path.read_text(encoding="utf-8")


class WriteFile:
    name = "write_file"
    description = (
        "Write content to a UTF-8 text file in the workspace, creating parent "
        "directories as needed. Overwrites if the file exists. Returns a "
        "confirmation string with the byte count."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012 — JSON Schema, deliberately shared
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Workspace-relative path.",
            },
            "content": {
                "type": "string",
                "description": "Full file contents to write.",
            },
        },
        "required": ["path", "content"],
    }

    async def execute(
        self, params: dict[str, Any], context: ToolContext
    ) -> str:
        try:
            path = _resolve_safe(context.workspace, params["path"])
        except ValueError as e:
            return f"ERROR: {e}"
        content = params["content"]
        if not isinstance(content, str):
            return "ERROR: content must be a string"
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = content.encode("utf-8")
        path.write_bytes(encoded)
        return f"wrote {len(encoded)} bytes to {params['path']}"


class ListFiles:
    name = "list_files"
    description = (
        "List the entries in a workspace directory (non-recursive). Each "
        "line is one entry; directories are suffixed with `/`."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012 — JSON Schema, deliberately shared
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": (
                    "Workspace-relative directory. Defaults to the workspace "
                    "root."
                ),
                "default": ".",
            }
        },
    }

    async def execute(
        self, params: dict[str, Any], context: ToolContext
    ) -> str:
        rel = params.get("path", ".") or "."
        try:
            if rel == ".":
                path = context.workspace.resolve()
            else:
                path = _resolve_safe(context.workspace, rel)
        except ValueError as e:
            return f"ERROR: {e}"
        if not path.exists():
            return f"ERROR: directory not found: {rel}"
        if not path.is_dir():
            return f"ERROR: not a directory: {rel}"
        entries = sorted(
            p.name + ("/" if p.is_dir() else "") for p in path.iterdir()
        )
        return "\n".join(entries) if entries else "(empty)"
