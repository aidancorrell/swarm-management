"""Orchestrator wave-concurrency tests.

The orchestrator runs each topological wave's independent tasks via
`asyncio.gather`. By default that's unbounded; `max_concurrency` gates
the wave behind a shared semaphore so at most N agents run at once
(rate-limit / cost control on wide plans).

These tests use a fake runtime that records peak in-flight concurrency
instead of calling a real provider.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest
from swarm_core.agents import load_agents_dir
from swarm_core.orchestrator import Orchestrator
from swarm_core.plans import Plan, PlanMeta, TaskDag
from swarm_core.runs import JobStatus
from swarm_core.runtime.agent_runtime import AgentRunResult

_WORKER_YAML = """\
id: worker
name: Worker
version: 0.1.0
description: A no-op worker for tests
abilities:
  languages:
    python: 50
  domains:
    api_design: 50
  task_types:
    implementation: 50
model:
  preferred: claude-opus-4-7
  fallback:
    - claude-sonnet-4-6
context_window_target: 10000
max_iterations: 1
cost_tier: cheap
tools: []
system_prompt_path: ./prompts/worker.system.md
output_schema: code_changes
"""


class _ConcurrencyProbeRuntime:
    """Fake runtime that records the peak number of overlapping runs."""

    def __init__(self) -> None:
        self.in_flight = 0
        self.peak = 0

    async def run(self, agent, **kwargs) -> AgentRunResult:
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            # Yield control so siblings in the same wave can overlap.
            await asyncio.sleep(0.01)
        finally:
            self.in_flight -= 1
        return AgentRunResult(output="ok", iterations=1, stop_reason="end_turn")


@pytest.fixture
def registry(tmp_path: Path):
    (tmp_path / "worker.yaml").write_text(_WORKER_YAML, encoding="utf-8")
    prompt = tmp_path / "prompts" / "worker.system.md"
    prompt.parent.mkdir(parents=True, exist_ok=True)
    prompt.write_text("system prompt", encoding="utf-8")
    return load_agents_dir(tmp_path)


def _wide_plan(n: int) -> Plan:
    """A plan with `n` independent root tasks (one wave, all parallel)."""
    dag = TaskDag.model_validate(
        {
            "tasks": [
                {"id": f"t{i}", "title": f"Task {i}", "agent_id": "worker"}
                for i in range(n)
            ]
        }
    )
    return Plan(
        dag=dag,
        meta=PlanMeta(plan_id="p", validated_at=datetime.now(UTC)),
    )


@pytest.mark.asyncio
async def test_max_concurrency_caps_wave(registry, tmp_path: Path) -> None:
    runtime = _ConcurrencyProbeRuntime()
    orch = Orchestrator(runtime, registry)  # type: ignore[arg-type]

    job = await orch.run(
        _wide_plan(5),
        spec="spec",
        workspace=tmp_path / "ws",
        max_concurrency=2,
    )

    assert job.status == JobStatus.COMPLETED
    assert runtime.peak == 2


@pytest.mark.asyncio
async def test_unbounded_when_max_concurrency_none(registry, tmp_path: Path) -> None:
    runtime = _ConcurrencyProbeRuntime()
    orch = Orchestrator(runtime, registry)  # type: ignore[arg-type]

    job = await orch.run(
        _wide_plan(5),
        spec="spec",
        workspace=tmp_path / "ws",
        max_concurrency=None,
    )

    assert job.status == JobStatus.COMPLETED
    assert runtime.peak == 5
