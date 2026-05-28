"""Tests for AgentRuntime: the LLM ↔ tool-call loop, with a fake ChatClient."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from swarm_core.agents import AgentDefinition
from swarm_core.providers.chat import ChatContentBlock, ChatResponse
from swarm_core.providers.registry import ProviderRegistry
from swarm_core.runtime import AgentRuntime
from swarm_core.tools import ToolContext, default_registry


class FakeChatClient:
    """Capture-and-replay ChatClient for unit tests.

    Queue responses with `.queue(...)`, inspect calls via `.calls`.
    """

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self._responses: list[ChatResponse] = []

    def queue(self, *responses: ChatResponse) -> None:
        self._responses.extend(responses)

    async def create(self, **kwargs: Any) -> ChatResponse:
        # Snapshot kwargs — the runtime mutates the messages list across
        # iterations, so we'd otherwise see the post-loop state.
        self.calls.append(copy.deepcopy(kwargs))
        if not self._responses:
            raise RuntimeError("FakeChatClient exhausted")
        return self._responses.pop(0)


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
    fake = FakeChatClient()
    fake.queue(ChatResponse(
        content=[ChatContentBlock(type="text", text="all done")],
        stop_reason="end_turn",
    ))
    runtime = AgentRuntime(client=fake, tools=default_registry())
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

    sent = fake.calls[0]
    assert sent["model"] == "claude-opus-4-7"
    assert sent["temperature"] == 0.2
    assert sent["system"] == "you are a test agent"
    assert sent["messages"][0]["content"] == "do the thing"
    # Tools were declared, so schemas should be passed.
    assert [t["name"] for t in sent["tools"]] == ["read_file", "write_file"]


async def test_run_executes_tool_calls_and_loops(tmp_path: Path) -> None:
    fake = FakeChatClient()
    fake.queue(
        ChatResponse(
            stop_reason="tool_use",
            content=[
                ChatContentBlock(
                    type="tool_use",
                    id="call-1",
                    name="write_file",
                    input={"path": "hello.txt", "content": "hi"},
                )
            ],
        ),
        ChatResponse(
            content=[ChatContentBlock(type="text", text="wrote it")],
            stop_reason="end_turn",
        ),
    )
    runtime = AgentRuntime(client=fake, tools=default_registry())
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
    second_call = fake.calls[1]
    user_msg = second_call["messages"][-1]
    assert user_msg["role"] == "user"
    assert user_msg["content"][0]["type"] == "tool_result"
    assert user_msg["content"][0]["tool_use_id"] == "call-1"


async def test_run_unknown_tool_surfaces_error(tmp_path: Path) -> None:
    fake = FakeChatClient()
    fake.queue(
        ChatResponse(
            stop_reason="tool_use",
            content=[
                ChatContentBlock(type="tool_use", id="c1", name="search_codebase", input={})
            ],
        ),
        ChatResponse(
            content=[ChatContentBlock(type="text", text="ok")],
            stop_reason="end_turn",
        ),
    )
    runtime = AgentRuntime(client=fake, tools=default_registry())
    # Agent declares no tools; model still emits a tool_use block for a tool
    # that is not registered. Runtime should capture the failure gracefully.
    agent = _make_agent(tools=[])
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
    fake = FakeChatClient()
    # Always returns tool_use → loop forever in theory.
    looping_response = ChatResponse(
        stop_reason="tool_use",
        content=[
            ChatContentBlock(
                type="tool_use",
                id="c",
                name="list_files",
                input={},
            )
        ],
    )
    fake.queue(looping_response, looping_response, looping_response)
    runtime = AgentRuntime(client=fake, tools=default_registry())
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
    fake = FakeChatClient()
    fake.queue(ChatResponse(
        content=[ChatContentBlock(type="text", text="done")],
        stop_reason="end_turn",
    ))
    runtime = AgentRuntime(client=fake, tools=default_registry())
    agent = _make_agent(tools=[])
    await runtime.run(
        agent,
        prompt="...",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="x", task_id="t1"),
    )
    sent = fake.calls[0]
    assert sent["tools"] is None


async def test_run_with_provider_registry(tmp_path: Path) -> None:
    """AgentRuntime accepts a ProviderRegistry and routes to the right client."""
    fake = FakeChatClient()
    fake.queue(ChatResponse(
        content=[ChatContentBlock(type="text", text="registry works")],
        stop_reason="end_turn",
    ))
    registry = ProviderRegistry()
    registry.register_chat("anthropic", fake)

    runtime = AgentRuntime(client=registry, tools=default_registry())
    result = await runtime.run(
        _make_agent(),
        prompt="test",
        system_prompt="...",
        context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
    )
    assert result.output == "registry works"


# ── Rate-limit retry tests ──────────────────────────────────────────────


class _FakeRateLimit(Exception):
    """Mimics an SDK RateLimitError that surfaces status_code + retry-after."""

    status_code = 429

    def __init__(self, message: str = "rate_limit_error: 429", retry_after: str | None = None):
        super().__init__(message)
        self._retry_after = retry_after

    @property
    def response(self) -> Any:
        outer = self

        class _Resp:
            status_code = 429
            class headers:
                @staticmethod
                def get(key: str) -> str | None:
                    if outer._retry_after is None:
                        return None
                    if key.lower() == "retry-after":
                        return outer._retry_after
                    return None
        return _Resp()


class FlakeyChatClient:
    """ChatClient that raises N errors before succeeding."""

    def __init__(self, errors: list[Exception], success: ChatResponse) -> None:
        self._errors = list(errors)
        self._success = success
        self.attempts = 0

    async def create(self, **kwargs: Any) -> ChatResponse:
        self.attempts += 1
        if self._errors:
            raise self._errors.pop(0)
        return self._success


async def test_runtime_retries_on_rate_limit(tmp_path: Path, monkeypatch: Any) -> None:
    """A 429 is transparently retried and the call eventually succeeds."""
    # Skip the real sleep so the test stays fast.
    import swarm_core.runtime.agent_runtime as ar
    monkeypatch.setattr(ar.asyncio, "sleep", lambda _s: _noop())

    success = ChatResponse(
        content=[ChatContentBlock(type="text", text="back from the brink")],
        stop_reason="end_turn",
    )
    flakey = FlakeyChatClient(
        errors=[_FakeRateLimit(retry_after="0")],
        success=success,
    )
    statuses: list[str] = []

    async def record_status(msg: str) -> None:
        statuses.append(msg)

    runtime = AgentRuntime(client=flakey, tools=default_registry())
    result = await runtime.run(
        _make_agent(),
        prompt="do",
        system_prompt="s",
        context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
        on_status_message=record_status,
    )
    assert flakey.attempts == 2  # 1 failure + 1 success
    assert result.output == "back from the brink"
    assert any("rate limited" in s for s in statuses)


async def test_runtime_gives_up_after_max_retries(tmp_path: Path, monkeypatch: Any) -> None:
    """If rate-limit errors keep coming, eventually the call raises."""
    import swarm_core.runtime.agent_runtime as ar
    monkeypatch.setattr(ar.asyncio, "sleep", lambda _s: _noop())

    flakey = FlakeyChatClient(
        errors=[_FakeRateLimit(retry_after="0") for _ in range(20)],
        success=ChatResponse(content=[], stop_reason="end_turn"),
    )
    runtime = AgentRuntime(client=flakey, tools=default_registry())

    import pytest
    with pytest.raises(_FakeRateLimit):
        await runtime.run(
            _make_agent(),
            prompt="do",
            system_prompt="s",
            context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
        )
    # _MAX_RETRIES = 6 means we attempt 7 times before giving up.
    assert flakey.attempts == ar._MAX_RETRIES + 1


async def test_runtime_does_not_retry_non_retryable_errors(tmp_path: Path) -> None:
    """A 401 / generic error is surfaced immediately without retry."""
    class _Unauthorized(Exception):
        status_code = 401

    flakey = FlakeyChatClient(
        errors=[_Unauthorized("bad token")],
        success=ChatResponse(content=[], stop_reason="end_turn"),
    )
    runtime = AgentRuntime(client=flakey, tools=default_registry())

    import pytest
    with pytest.raises(_Unauthorized):
        await runtime.run(
            _make_agent(),
            prompt="do",
            system_prompt="s",
            context=ToolContext(workspace=tmp_path, agent_id="test-agent", task_id="t1"),
        )
    assert flakey.attempts == 1


async def _noop() -> None:
    return None
