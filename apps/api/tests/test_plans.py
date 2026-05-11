"""Tests for /plans/validate."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _task(tid: str, *, agent: str = "backend-coder", deps: list[str] | None = None):
    return {
        "id": tid,
        "title": f"Task {tid}",
        "agent_id": agent,
        "depends_on": deps or [],
    }


def test_validate_returns_waves_and_unknown_agents(client: TestClient) -> None:
    res = client.post(
        "/plans/validate",
        json={
            "tasks": [
                _task("scaffold", agent="scaffolder"),
                _task("api", agent="backend-coder", deps=["scaffold"]),
                _task("ui", agent="ghost-agent", deps=["scaffold"]),
                _task("review", agent="reviewer", deps=["api", "ui"]),
            ]
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["waves"][0] == ["scaffold"]
    assert sorted(body["waves"][1]) == ["api", "ui"]
    assert body["waves"][2] == ["review"]
    # Only `architect` and `planner` are in the loaded registry today, so
    # every agent_id in this DAG should be flagged. We at minimum expect the
    # explicit ghost-agent to show up.
    assert "ui" in body["unknown_agents"]


def test_validate_rejects_cycle(client: TestClient) -> None:
    res = client.post(
        "/plans/validate",
        json={
            "tasks": [
                _task("a", deps=["b"]),
                _task("b", deps=["a"]),
            ]
        },
    )
    assert res.status_code == 422


def test_validate_rejects_bad_shape(client: TestClient) -> None:
    res = client.post("/plans/validate", json={"tasks": []})
    assert res.status_code == 422


def test_validate_flags_no_unknowns_when_registry_matches(
    client: TestClient,
) -> None:
    # Both architect and planner are loaded built-ins.
    res = client.post(
        "/plans/validate",
        json={
            "tasks": [
                _task("spec", agent="architect"),
                _task("plan", agent="planner", deps=["spec"]),
            ]
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["unknown_agents"] == []
