"""Tests for the /jobs/{id}/spec and /jobs/{id}/plan endpoints.

These surface the persisted intermediate artifacts (architect's spec,
planner's DAG) so the artifact page + post-mortem flows can show what
went into a run.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from swarm_api import store as _store
from swarm_core.plans import Plan, PlanMeta, TaskDag
from swarm_core.runs import JobRun, JobStatus


def _make_plan(plan_id: str = "test-plan") -> Plan:
    dag = TaskDag.model_validate(
        {
            "tasks": [
                {
                    "id": "scaffold",
                    "title": "Set up project",
                    "description": "Make pyproject.toml.",
                    "agent_id": "scaffolder",
                    "depends_on": [],
                    "deliverables": ["pyproject.toml"],
                    "complexity": "small",
                }
            ]
        }
    )
    return Plan(
        dag=dag,
        meta=PlanMeta(
            plan_id=plan_id,
            validated_at=datetime.now(UTC),
            spec_hash=None,
            planner_model=None,
        ),
    )


def _seed_job(spec: str, plan: Plan | None) -> str:
    job_id = secrets.token_hex(8)
    job = JobRun(
        job_id=job_id,
        plan_id=plan.meta.plan_id if plan else "p",
        status=JobStatus.COMPLETED,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
        workspace="/tmp/swarm-test",
        tasks={},
    )
    _store.create_entry(job, plan=plan, spec=spec)
    return job_id


def test_get_spec_returns_markdown(client: TestClient) -> None:
    _store.clear()
    job_id = _seed_job(
        spec="# My Spec\n\nThis is the spec body.\n",
        plan=_make_plan(),
    )

    r = client.get(f"/jobs/{job_id}/spec")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/markdown")
    assert "# My Spec" in r.text
    _store.clear()


def test_get_spec_404_when_missing(client: TestClient) -> None:
    _store.clear()
    job_id = _seed_job(spec="", plan=_make_plan())

    r = client.get(f"/jobs/{job_id}/spec")
    assert r.status_code == 404
    assert "no spec persisted" in r.json()["detail"]
    _store.clear()


def test_get_plan_returns_plan_json(client: TestClient) -> None:
    _store.clear()
    plan = _make_plan("my-plan-id")
    job_id = _seed_job(spec="# Spec", plan=plan)

    r = client.get(f"/jobs/{job_id}/plan")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["plan_id"] == "my-plan-id"
    assert len(body["dag"]["tasks"]) == 1
    assert body["dag"]["tasks"][0]["id"] == "scaffold"
    _store.clear()


def test_get_plan_404_when_missing(client: TestClient) -> None:
    _store.clear()
    job_id = _seed_job(spec="# Spec", plan=None)

    r = client.get(f"/jobs/{job_id}/plan")
    assert r.status_code == 404
    _store.clear()


def test_get_spec_404_when_job_missing(client: TestClient) -> None:
    r = client.get("/jobs/does-not-exist/spec")
    assert r.status_code == 404
