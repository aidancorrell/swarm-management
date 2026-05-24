"""Tests for the file tools and their workspace boundary enforcement."""

from __future__ import annotations

from pathlib import Path

import pytest
from swarm_core.tools import ListFiles, ReadFile, ToolContext, WriteFile, default_registry


@pytest.fixture
def context(tmp_path: Path) -> ToolContext:
    return ToolContext(workspace=tmp_path, agent_id="scaffolder", task_id="t1")


async def test_write_then_read(context: ToolContext) -> None:
    write = WriteFile()
    read = ReadFile()
    result = await write.execute({"path": "src/a.py", "content": "x = 1\n"}, context)
    assert "wrote" in result
    assert (context.workspace / "src" / "a.py").read_text() == "x = 1\n"
    body = await read.execute({"path": "src/a.py"}, context)
    assert body == "x = 1\n"


async def test_read_missing(context: ToolContext) -> None:
    body = await ReadFile().execute({"path": "missing.txt"}, context)
    assert body.startswith("ERROR:")
    assert "not found" in body


async def test_read_rejects_absolute(context: ToolContext) -> None:
    body = await ReadFile().execute({"path": "/etc/passwd"}, context)
    assert body.startswith("ERROR:")
    assert "absolute" in body


async def test_read_rejects_traversal(context: ToolContext) -> None:
    body = await ReadFile().execute({"path": "../escape.txt"}, context)
    assert body.startswith("ERROR:")
    assert "escapes" in body


async def test_write_rejects_absolute(context: ToolContext) -> None:
    body = await WriteFile().execute(
        {"path": "/tmp/escape.txt", "content": "x"}, context
    )
    assert body.startswith("ERROR:")
    assert "absolute" in body


async def test_write_rejects_traversal(context: ToolContext) -> None:
    body = await WriteFile().execute(
        {"path": "../escape.txt", "content": "x"}, context
    )
    assert body.startswith("ERROR:")
    assert "escapes" in body


async def test_write_creates_parents(context: ToolContext) -> None:
    await WriteFile().execute(
        {"path": "a/b/c/d.txt", "content": "hi"}, context
    )
    assert (context.workspace / "a/b/c/d.txt").read_text() == "hi"


async def test_list_files(context: ToolContext) -> None:
    write = WriteFile()
    await write.execute({"path": "a.py", "content": "x"}, context)
    await write.execute({"path": "b.py", "content": "x"}, context)
    await write.execute({"path": "sub/c.py", "content": "x"}, context)

    listing = await ListFiles().execute({}, context)
    lines = listing.splitlines()
    assert "a.py" in lines
    assert "b.py" in lines
    assert "sub/" in lines


async def test_list_empty(context: ToolContext) -> None:
    listing = await ListFiles().execute({}, context)
    assert listing == "(empty)"


async def test_list_subdir(context: ToolContext) -> None:
    await WriteFile().execute({"path": "sub/a.py", "content": "x"}, context)
    listing = await ListFiles().execute({"path": "sub"}, context)
    assert "a.py" in listing.splitlines()


async def test_default_registry_has_file_tools() -> None:
    r = default_registry()
    assert "read_file" in r
    assert "write_file" in r
    assert "list_files" in r


async def test_registry_anthropic_schemas() -> None:
    r = default_registry()
    schemas = r.anthropic_schemas(["write_file", "read_file"])
    assert [s["name"] for s in schemas] == ["write_file", "read_file"]
    for s in schemas:
        assert s["description"]
        assert s["input_schema"]["type"] == "object"


async def test_registry_skips_unknown_tool() -> None:
    # Unknown tool names are silently omitted so optional runtime-injected
    # tools (e.g. code_search) can appear in agent YAML without errors.
    r = default_registry()
    assert r.anthropic_schemas(["does_not_exist"]) == []


async def test_registry_rejects_duplicate_registration() -> None:
    r = default_registry()
    with pytest.raises(ValueError, match="already"):
        r.register(ReadFile())
