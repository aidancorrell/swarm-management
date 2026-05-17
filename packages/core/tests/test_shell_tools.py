"""Tests for execute_shell and run_tests tools (direct mode)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from swarm_core.tools.base import ToolContext
from swarm_core.tools.shell import ExecuteShell, RunTests


def _ctx(workspace: Path) -> ToolContext:
    return ToolContext(workspace=workspace, agent_id="test", task_id="t1")


@pytest.mark.asyncio
async def test_execute_shell_runs_command(tmp_path: Path) -> None:
    tool = ExecuteShell()
    result = await tool.execute({"command": "echo hello"}, _ctx(tmp_path))
    assert "hello" in result
    assert "exit code: 0" in result


@pytest.mark.asyncio
async def test_execute_shell_empty_command_errors(tmp_path: Path) -> None:
    tool = ExecuteShell()
    result = await tool.execute({"command": ""}, _ctx(tmp_path))
    assert result.startswith("ERROR:")


@pytest.mark.asyncio
async def test_execute_shell_nonzero_exit(tmp_path: Path) -> None:
    tool = ExecuteShell()
    # `exit 1` is a shell builtin; use `false` or python -c "exit(1)"
    result = await tool.execute(
        {"command": f"{sys.executable} -c 'import sys; sys.exit(1)'"},
        _ctx(tmp_path),
    )
    assert "exit code: 1" in result
    assert "[FAILED]" in result


@pytest.mark.asyncio
async def test_execute_shell_uses_workspace_as_cwd(tmp_path: Path) -> None:
    (tmp_path / "marker.txt").write_text("found")
    tool = ExecuteShell()
    result = await tool.execute({"command": f"{sys.executable} -c \"import os; print(os.listdir('.'))\""}, _ctx(tmp_path))
    assert "marker.txt" in result


@pytest.mark.asyncio
async def test_run_tests_zero_exit_shows_passed(tmp_path: Path) -> None:
    tool = RunTests()
    result = await tool.execute({"command": f"{sys.executable} -c 'print(\"tests ok\")'"},
                                 _ctx(tmp_path))
    assert "tests ok" in result
    assert "[PASSED]" in result
    assert "exit code: 0" in result


@pytest.mark.asyncio
async def test_run_tests_nonzero_shows_failed(tmp_path: Path) -> None:
    tool = RunTests()
    result = await tool.execute(
        {"command": f"{sys.executable} -c 'import sys; print(\"FAILED 2\"); sys.exit(2)'"},
        _ctx(tmp_path),
    )
    assert "FAILED 2" in result
    assert "[FAILED]" in result
    assert "exit code: 2" in result


@pytest.mark.asyncio
async def test_run_tests_empty_command_errors(tmp_path: Path) -> None:
    tool = RunTests()
    result = await tool.execute({"command": "   "}, _ctx(tmp_path))
    assert result.startswith("ERROR:")
