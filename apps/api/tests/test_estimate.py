"""Tests for POST /estimate."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient


def _plan(tasks: list[dict]) -> dict:
    return {
        "dag": {"tasks": tasks},
        "meta": {
            "plan_id": "test-plan",
            "validated_at": datetime.now(UTC).isoformat(),
        },
    }


def _task(tid: str, agent: str = "backend-coder") -> dict:
    return {"id": tid, "title": f"Task {tid}", "agent_id": agent, "depends_on": []}


def test_estimate_returns_per_task_and_total(client: TestClient) -> None:
    res = client.post(
        "/estimate",
        json={
            "plan": _plan([_task("scaffold", "scaffolder"), _task("api", "backend-coder")]),
            "max_tokens_per_task": 8192,
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert len(body["tasks"]) == 2
    assert body["total_cost_usd"] > 0
    assert body["total_input_tokens"] == 2 * 3000
    assert body["total_output_tokens"] == 2 * int(8192 * 0.25)
    assert body["currency"] == "USD"


def test_estimate_uses_agent_model(client: TestClient) -> None:
    res = client.post(
        "/estimate",
        json={"plan": _plan([_task("review", "reviewer")])},
    )
    assert res.status_code == 200
    body = res.json()
    task = body["tasks"][0]
    assert task["model"] == "claude-sonnet-4-6"
    assert task["cost_usd"] > 0


def test_estimate_handles_unknown_agent_gracefully(client: TestClient) -> None:
    res = client.post(
        "/estimate",
        json={"plan": _plan([_task("x", "ghost-agent")])},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["tasks"][0]["cost_usd"] > 0  # uses default price
