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


def test_validate_returns_plan_meta_waves_and_unknowns(client: TestClient) -> None:
    res = client.post(
        "/plans/validate",
        json={
            "dag": {
                "tasks": [
                    _task("scaffold", agent="scaffolder"),
                    _task("api", agent="backend-coder", deps=["scaffold"]),
                    _task("ui", agent="ghost-agent", deps=["scaffold"]),
                    _task("review", agent="reviewer", deps=["api", "ui"]),
                ]
            },
            "spec": "# Spec\n",
            "planner_model": "claude-opus-4-7",
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["waves"][0] == ["scaffold"]
    assert sorted(body["waves"][1]) == ["api", "ui"]
    assert body["waves"][2] == ["review"]
    assert "ui" in body["unknown_agents"]

    plan = body["plan"]
    assert plan["dag"]["tasks"][0]["id"] == "scaffold"
    meta = plan["meta"]
    assert meta["plan_id"]  # non-empty
    assert meta["validated_at"]
    assert meta["spec_hash"] and len(meta["spec_hash"]) == 64
    assert meta["planner_model"] == "claude-opus-4-7"


def test_validate_rejects_cycle(client: TestClient) -> None:
    res = client.post(
        "/plans/validate",
        json={
            "dag": {
                "tasks": [
                    _task("a", deps=["b"]),
                    _task("b", deps=["a"]),
                ]
            }
        },
    )
    assert res.status_code == 422


def test_validate_rejects_bad_shape(client: TestClient) -> None:
    res = client.post("/plans/validate", json={"dag": {"tasks": []}})
    assert res.status_code == 422


def test_validate_flags_no_unknowns_when_registry_matches(
    client: TestClient,
) -> None:
    res = client.post(
        "/plans/validate",
        json={
            "dag": {
                "tasks": [
                    _task("spec", agent="architect"),
                    _task("plan", agent="planner", deps=["spec"]),
                ]
            }
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["unknown_agents"] == []
    assert body["plan"]["meta"]["spec_hash"] is None  # spec omitted
    assert body["plan"]["meta"]["planner_model"] is None
