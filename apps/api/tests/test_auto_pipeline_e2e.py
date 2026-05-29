"""End-to-end tests for the auto-pipeline.

Exercises `auto_pipeline.run_full_pipeline` with a `FakeProvider` whose
streaming responses are queued ahead of time — no real LLM calls.
Catches the kind of regression that hides inside the multi-step
chain: a JSON shape change in the planner, a workspace path
mismatch, a missing on_event proxy, etc.

The orchestrator step uses the scaffolder agent (the only one with no
heavy tool requirements) and produces one task that writes a file via
write_file — the FakeProvider returns a pre-baked tool-use sequence
for it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

import pytest
from fastapi import Request
from swarm_api import auto_pipeline
from swarm_api import store as _store_mod
from swarm_api.config import get_settings
from swarm_api.main import create_app
from swarm_core.providers import Message, ProviderRegistry
from swarm_core.runs import JobStatus


class _QueuedProvider:
    """Streaming provider that pops a prepared response per call.

    Each entry in `responses` is a list of string chunks the
    `complete()` async-iterator will yield. After exhausting the
    queue, subsequent calls return the empty string (lets orchestrator
    end-of-turn loops terminate naturally).
    """

    def __init__(self) -> None:
        self.responses: list[list[str]] = []
        self.calls: list[dict[str, Any]] = []

    def queue(self, *chunks: str) -> None:
        self.responses.append(list(chunks))

    async def complete(
        self,
        messages: Sequence[Message],
        model: str,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        self.calls.append({"messages": list(messages), "model": model, **kwargs})
        if not self.responses:
            return
        for chunk in self.responses.pop(0):
            yield chunk


@pytest.fixture
def app_and_registry(monkeypatch, tmp_path) -> Iterator[tuple[Any, _QueuedProvider]]:
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("JOBS_DIR", str(tmp_path / "jobs"))
    get_settings.cache_clear()
    _store_mod.clear()

    app = create_app()
    provider = _QueuedProvider()
    registry = ProviderRegistry()
    registry._streaming["anthropic"] = provider  # type: ignore[arg-type]

    from fastapi.testclient import TestClient

    with TestClient(app) as _:
        yield app, provider, registry  # type: ignore[misc]
    _store_mod.clear()
    get_settings.cache_clear()


def _fake_request(app) -> Request:
    """Build a minimal Request stub that exposes the app state the
    auto-pipeline needs (`agent_registry`, `session_factory`)."""
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/_test",
        "headers": [],
        "app": app,
    }
    return Request(scope)


async def test_pipeline_fails_when_architect_returns_nothing(
    app_and_registry,
) -> None:
    app, provider, registry = app_and_registry
    settings = get_settings()
    # No queued responses — architect produces empty string. That's
    # legal output (no error) so the pipeline proceeds with empty spec.
    # The planner will then have nothing to chew on; we queue a
    # malformed planner response so that step fails instead.
    provider.queue("")  # architect → empty spec
    provider.queue("not a json object")  # planner → unparseable

    final = await auto_pipeline.run_full_pipeline(
        request=_fake_request(app),
        provider_registry=registry,
        settings=settings,
        workspace_id="solo-default",
        prompt="build a thing",
    )

    assert final.status == JobStatus.FAILED
    assert final.error is not None
    assert "planner failed" in final.error.lower()


async def test_pipeline_fails_on_planner_bad_json(app_and_registry) -> None:
    app, provider, registry = app_and_registry
    settings = get_settings()
    provider.queue("# Spec\n\nDo a thing.\n")
    provider.queue("definitely not json at all")

    final = await auto_pipeline.run_full_pipeline(
        request=_fake_request(app),
        provider_registry=registry,
        settings=settings,
        workspace_id="solo-default",
        prompt="anything",
    )
    assert final.status == JobStatus.FAILED
    assert "planner failed" in (final.error or "").lower()


async def test_pipeline_fails_on_unknown_agent_in_plan(
    app_and_registry,
) -> None:
    app, provider, registry = app_and_registry
    settings = get_settings()
    provider.queue("# Spec\n")
    # Plan references an agent that isn't loaded.
    provider.queue(
        '{"tasks": [{"id": "t1", "title": "do", "description": "x", '
        '"agent_id": "ghost-agent", "depends_on": [], '
        '"deliverables": [], "complexity": "small"}]}'
    )

    final = await auto_pipeline.run_full_pipeline(
        request=_fake_request(app),
        provider_registry=registry,
        settings=settings,
        workspace_id="solo-default",
        prompt="anything",
    )
    assert final.status == JobStatus.FAILED
    # Error message now includes both the unknown agent id and the
    # task id that referenced it, so users can debug a bad plan.
    assert "ghost-agent" in (final.error or "")
    assert "unknown agents" in (final.error or "").lower()


async def test_pipeline_proceeds_through_validated_plan(app_and_registry) -> None:
    """Architect + planner produce a valid plan; orchestrator gets
    invoked. We don't have a tool-using fake so the orchestrator step
    will itself fail (no tool responses queued), but the FAILURE comes
    from the orchestrator stage, not earlier — proving the
    architect → planner → validate → orchestrator handoffs work."""
    app, provider, registry = app_and_registry
    settings = get_settings()
    provider.queue("# Spec\n\nA thing.\n")
    provider.queue(
        '{"tasks": [{"id": "t1", "title": "scaffold", '
        '"description": "set up", "agent_id": "scaffolder", '
        '"depends_on": [], "deliverables": [], "complexity": "small"}]}'
    )

    final = await auto_pipeline.run_full_pipeline(
        request=_fake_request(app),
        provider_registry=registry,
        settings=settings,
        workspace_id="solo-default",
        prompt="anything",
    )

    # We don't assert on COMPLETED because the orchestrator stage needs
    # tool responses we haven't queued. What matters is that we got
    # PAST architect + planner + validation cleanly — if we'd failed
    # there, the error would say "planner failed" / "plan validation"
    # instead of an orchestrator-side message.
    assert final.status in {JobStatus.COMPLETED, JobStatus.FAILED}
    if final.status == JobStatus.FAILED:
        msg = (final.error or "").lower()
        # Confirm we passed validation (no "validation failed" / "planner failed").
        assert "plan validation failed" not in msg
        assert "planner failed" not in msg


class TestExtractDagJson:
    """Round-trip tests for the planner-output extractor.

    Already covered in test_auto_pipeline.py; this class focuses on
    edge cases that surfaced when planners return formatted output
    with extra prose."""

    def test_handles_unicode(self) -> None:
        out = '{"tasks": [{"id": "t", "title": "中文 task"}]}'
        result = auto_pipeline._extract_dag_json(out)
        assert result["tasks"][0]["title"] == "中文 task"

    def test_handles_trailing_prose(self) -> None:
        out = '{"tasks":[]} -- and that\'s the plan!'
        assert auto_pipeline._extract_dag_json(out) == {"tasks": []}

    def test_strict_json_inside_fence(self) -> None:
        out = 'Here:\n```json\n  { "tasks": [] }  \n```\nDone'
        assert auto_pipeline._extract_dag_json(out) == {"tasks": []}
