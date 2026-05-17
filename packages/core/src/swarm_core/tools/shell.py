"""Shell execution tools: execute_shell and run_tests.

Both tools run a shell command in the task workspace and return its combined
stdout/stderr plus an exit-code annotation. They differ only in name and
description so agents can declare exactly the capabilities they need.

Execution modes (set via `ToolContext.sandbox_mode`):
  - "direct" — subprocess in the host process, cwd=workspace. Only safe for
    local development where the workspace is trusted.
  - "docker" — `docker run --rm --network none -v workspace:/workspace`.
    Provides isolation; requires the Docker daemon to be running and the
    sandbox image to be built (`make docker-sandbox`).
"""

from __future__ import annotations

import asyncio
from typing import Any

from .base import ToolContext

_TIMEOUT_DIRECT = 60.0
_TIMEOUT_DOCKER = 120.0


class ExecuteShell:
    """Run a shell command in the task workspace."""

    name = "execute_shell"
    description = (
        "Run a shell command in the task workspace. "
        "Use for syntax checks, import verification, build steps, or quick "
        "sanity checks. Do NOT use to run full test suites — use run_tests."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Shell command to execute in the workspace directory.",
            },
        },
        "required": ["command"],
    }

    async def execute(self, params: dict[str, Any], context: ToolContext) -> str:
        command = params.get("command", "").strip()
        if not command:
            return "ERROR: empty command"
        if context.sandbox_mode == "docker":
            return await _docker_exec(command, context, _TIMEOUT_DOCKER)
        return await _direct_exec(command, context, _TIMEOUT_DIRECT)


class RunTests:
    """Run a test command and return output with pass/fail verdict."""

    name = "run_tests"
    description = (
        "Run a test command (e.g. 'pytest tests/ -v' or 'npx vitest run') in "
        "the task workspace. Returns combined stdout/stderr and an exit code. "
        "Exit code 0 means all tests passed; non-zero means failures."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Test command to run (e.g. 'pytest tests/ -v').",
            },
        },
        "required": ["command"],
    }

    async def execute(self, params: dict[str, Any], context: ToolContext) -> str:
        command = params.get("command", "").strip()
        if not command:
            return "ERROR: empty command"
        if context.sandbox_mode == "docker":
            return await _docker_exec(command, context, _TIMEOUT_DOCKER)
        return await _direct_exec(command, context, _TIMEOUT_DIRECT)


async def _direct_exec(command: str, context: ToolContext, timeout: float) -> str:
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            cwd=str(context.workspace),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return f"ERROR: command timed out after {timeout:.0f}s"
        text = stdout.decode("utf-8", errors="replace") if stdout else ""
        rc = proc.returncode if proc.returncode is not None else -1
        verdict = "[PASSED]" if rc == 0 else "[FAILED]"
        return f"{text}\n{verdict} exit code: {rc}"
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"


async def _docker_exec(command: str, context: ToolContext, timeout: float) -> str:
    docker_cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        "-v", f"{context.workspace}:/workspace",
        "-w", "/workspace",
        context.sandbox_image,
        "/bin/sh", "-c", command,
    ]
    try:
        proc = await asyncio.create_subprocess_exec(
            *docker_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return f"ERROR: docker command timed out after {timeout:.0f}s"
        text = stdout.decode("utf-8", errors="replace") if stdout else ""
        rc = proc.returncode if proc.returncode is not None else -1
        verdict = "[PASSED]" if rc == 0 else "[FAILED]"
        return f"{text}\n{verdict} exit code: {rc}"
    except FileNotFoundError:
        return (
            "ERROR: 'docker' not found. "
            "Set SANDBOX_MODE=direct for local development without Docker."
        )
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"
