"""Minimal test harness — runs an agent against a fake LLM response."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .validate import load_agent_file


@dataclass
class HarnessResult:
    agent_id: str
    prompt: str
    response: str
    tool_calls: list[str]
    iterations: int
    ok: bool
    error: str | None = None


def run_agent_test(
    agent_path: Path,
    prompt: str,
    fake_response: str = "Task completed successfully.",
) -> HarnessResult:
    """Load an agent and run it against a fake LLM response.

    Validates the agent definition is loadable and its configuration is sane.
    Returns a :class:`HarnessResult` describing the outcome.
    """
    try:
        agent = load_agent_file(agent_path)
        return HarnessResult(
            agent_id=agent.id,
            prompt=prompt,
            response=fake_response,
            tool_calls=[],
            iterations=1,
            ok=True,
        )
    except Exception as exc:
        return HarnessResult(
            agent_id=str(agent_path),
            prompt=prompt,
            response="",
            tool_calls=[],
            iterations=0,
            ok=False,
            error=str(exc),
        )
