"""Tests for AgentRuntime: the LLM ↔ tool-call loop, with a fake Anthropic client."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from swarm_core.agents import AgentDefinition
from swarm_core.runtime import AgentRuntime
from swarm_core.tools import ToolContext, default_registry


@dataclass
class FakeBlock:
    type: str
    text: str = ""
    id: str = ""
    name: str = ""
    input: dict[str, Any] = field(default_factory=dict)


@dataclass
class FakeResponse:
    content: list[FakeBlock]
    stop_reason: str = "end_turn"


class FakeMessages:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.responses: list[FakeResponse] = []

    def returns(self, *responses: FakeResponse) -> FakeMessages:
        self.responses = list(responses)
        return self

    async def create(self, **kwargs: Any) -> FakeResponse:
        # Snapshot kwargs — the runtime mutates the messages list across
        # iterations, so we'd otherwise see the post-loop state.
        self.calls.append(copy.deepcopy(kwargs))
        if not self.responses:
            raise RuntimeError("FakeMessages exhausted")
        return self.responses.pop(0)


class FakeAnthropic:
    def __init__(self) -> None:
        self.messages = FakeMessages()


def _make_agent(**overrides: Any) -> AgentDefinition:
    payload: dict[str, Any] = {
        "id": "test-agent",
        "name": "Test",
        "model": {"preferred": "claude-opus-4-7", "temperature": 0.2},
        "tools": ["read_file", "write_file"],
        "max_iterations": 3,
        "system_prompt_path": "./prompts/test.system.md",
    }
    payload.update(overrides)
    return AgentDefinition.model_validate(payload)


async def test_run_returns_text_on_end_turn(tmp_path: Path) -> None:
    client = FakeAnthropic()
    client.messages.returns(
        FakeResponse(content=[FakeBlock(type="text", text="all done")])
    )
    runtime = AgentRuntime(client=client, tools=default_registry())
    result = await runtime.run(
        _make_agent(),
        prompt="do the thing",
        system_prompt="you are a test agent",
        context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
    )
    assert result.output == "all done"
    assert result.iterations == 1
    assert result.stop_reason == "end_turn"
    assert result.tool_calls == []

    sent = client.messages.calls[0]
    assert sent["model"] == "claude-opus-4-7"
    assert sent["temperature"] == 0.2
    assert sent["system"] == "you are a test agent"
    assert sent["messages"][0]["content"] == "do the thing"
    # Tools were declared, so schemas should be passed.
    assert [t["name"] for t in sent["tools"]] == ["read_file", "write_file"]


async def test_run_executes_tool_calls_and_loops(tmp_path: Path) -> None:
    client = FakeAnthropic()
    client.messages.returns(
        FakeResponse(
            stop_reason="tool_use",
            content=[
                FakeBlock(
                    type="tool_use",
                    id="call-1",
                    name="write_file",
                    input={"path": "hello.txt", "content": "hi"},
                )
            ],
        ),
        FakeResponse(content=[FakeBlock(type="text", text="wrote it")]),
    )
    runtime = AgentRuntime(client=client, tools=default_registry())
    result = await runtime.run(
        _make_agent(),
        prompt="write hello.txt",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
    )
    assert result.iterations == 2
    assert result.output == "wrote it"
    assert len(result.tool_calls) == 1
    rec = result.tool_calls[0]
    assert rec.name == "write_file"
    assert rec.input == {"path": "hello.txt", "content": "hi"}
    assert rec.error is None
    # The actual side effect.
    assert (tmp_path / "hello.txt").read_text() == "hi"

    # The second LLM call must have received the tool_result.
    second_call = client.messages.calls[1]
    user_msg = second_call["messages"][-1]
    assert user_msg["role"] == "user"
    assert user_msg["content"][0]["type"] == "tool_result"
    assert user_msg["content"][0]["tool_use_id"] == "call-1"


async def test_run_unknown_tool_surfaces_error(tmp_path: Path) -> None:
    client = FakeAnthropic()
    client.messages.returns(
        FakeResponse(
            stop_reason="tool_use",
            content=[
                FakeBlock(
                    type="tool_use", id="c1", name="run_tests", input={}
                )
            ],
        ),
        FakeResponse(content=[FakeBlock(type="text", text="ok")]),
    )
    runtime = AgentRuntime(client=client, tools=default_registry())
    # Agent declares only run_tests, which isn't in default_registry.
    agent = _make_agent(tools=[])  # bypass declared-tools restriction
    # We have to override declared tools to call unknown ones; simulate by
    # giving the model a tool call for a tool it didn't declare. Runtime
    # should still capture the failure.
    result = await runtime.run(
        agent,
        prompt="...",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="x", task_id="t1"),
    )
    assert result.iterations == 2
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].error and "unknown tool" in result.tool_calls[0].error


async def test_run_respects_max_iterations(tmp_path: Path) -> None:
    client = FakeAnthropic()
    # Always returns tool_use → loop forever in theory.
    looping_response = FakeResponse(
        stop_reason="tool_use",
        content=[
            FakeBlock(
                type="tool_use",
                id="c",
                name="list_files",
                input={},
            )
        ],
    )
    client.messages.returns(looping_response, looping_response, looping_response)
    runtime = AgentRuntime(client=client, tools=default_registry())
    agent = _make_agent(max_iterations=3)
    result = await runtime.run(
        agent,
        prompt="...",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="x", task_id="t1"),
    )
    assert result.iterations == 3
    assert result.stop_reason == "max_iterations"


async def test_run_passes_no_tools_for_empty_list(tmp_path: Path) -> None:
    client = FakeAnthropic()
    client.messages.returns(
        FakeResponse(content=[FakeBlock(type="text", text="done")])
    )
    runtime = AgentRuntime(client=client, tools=default_registry())
    agent = _make_agent(tools=[])
    await runtime.run(
        agent,
        prompt="...",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="x", task_id="t1"),
    )
    sent = client.messages.calls[0]
    assert "tools" not in sent
