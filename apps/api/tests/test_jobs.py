"""Tests for /jobs endpoints — synchronous /jobs/run (B1 compat) and async
POST /jobs + GET /jobs/{id} + GET /jobs/{id}/events + GET /jobs/{id}/download.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from swarm_api import store as job_store
from swarm_api.config import get_settings
from swarm_api.deps import get_provider_registry
from swarm_api.main import create_app
from swarm_core.providers import ProviderRegistry
from swarm_core.providers.chat import ChatContentBlock, ChatResponse


class FakeChatClient:
    """Capture-and-replay ChatClient for job endpoint tests."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self._responses: list[ChatResponse] = []

    def queue(self, *responses: ChatResponse) -> None:
        self._responses.extend(responses)

    async def create(self, **kwargs: Any) -> ChatResponse:
        self.calls.append(copy.deepcopy(kwargs))
        if not self._responses:
            raise RuntimeError("FakeChatClient exhausted")
        return self._responses.pop(0)


def _make_registry(fake_chat: FakeChatClient) -> ProviderRegistry:
    """Wrap a FakeChatClient in a ProviderRegistry."""
    registry = ProviderRegistry()
    registry.register_chat("anthropic", fake_chat)
    return registry


@pytest.fixture
def fake_chat() -> FakeChatClient:
    return FakeChatClient()


@pytest.fixture(autouse=True)
def _clear_job_store() -> Iterator[None]:
    """Wipe the in-memory store between tests."""
    job_store.clear()
    yield
    job_store.clear()


@pytest.fixture
def job_client(
    fake_chat: FakeChatClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("JOBS_DIR", str(tmp_path / "jobs"))
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    get_settings.cache_clear()
    app = create_app()
    fake_registry = _make_registry(fake_chat)
    app.dependency_overrides[get_provider_registry] = lambda: fake_registry
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _plan(plan_id: str = "test-plan-1") -> dict[str, Any]:
    return {
        "dag": {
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
        },
        "meta": {
            "plan_id": plan_id,
            "validated_at": "2026-05-11T00:00:00+00:00",
            "spec_hash": None,
            "planner_model": "claude-opus-4-7",
        },
    }


def test_run_completes_a_single_task_job(
    job_client: TestClient, fake_chat: FakeChatClient, tmp_path: Path
) -> None:
    fake_chat.queue(
        ChatResponse(
            stop_reason="tool_use",
            content=[
                ChatContentBlock(
                    type="tool_use",
                    id="c1",
                    name="write_file",
                    input={"path": "pyproject.toml", "content": "[project]\nname = 'x'\n"},
                )
            ],
        ),
        ChatResponse(
            content=[ChatContentBlock(type="text", text="scaffolded.")],
            stop_reason="end_turn",
        ),
    )

    res = job_client.post(
        "/jobs/run",
        json={"plan": _plan("p-success"), "spec": "# Spec\nBuild a CLI."},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "completed"
    assert body["plan_id"] == "p-success"

    tr = body["tasks"]["scaffold"]
    assert tr["status"] == "completed"
    assert tr["iterations"] == 2
    assert tr["output"] == "scaffolded."
    assert len(tr["tool_calls"]) == 1
    assert tr["tool_calls"][0]["name"] == "write_file"

    # The actual file should exist in the per-job workspace.
    workspace = Path(body["workspace"])
    assert (workspace / "pyproject.toml").read_text() == "[project]\nname = 'x'\n"


def test_run_marks_dependents_skipped_when_upstream_fails(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    # First task uses an unknown agent — it'll be flagged FAILED before any
    # LLM call. The dependent task should be SKIPPED.
    plan = _plan("p-skipped")
    plan["dag"]["tasks"] = [
        {
            "id": "first",
            "title": "first",
            "description": "",
            "agent_id": "ghost-agent",  # not in registry
            "depends_on": [],
            "deliverables": [],
            "complexity": "small",
        },
        {
            "id": "second",
            "title": "second",
            "description": "",
            "agent_id": "scaffolder",
            "depends_on": ["first"],
            "deliverables": [],
            "complexity": "small",
        },
    ]
    res = job_client.post("/jobs/run", json={"plan": plan, "spec": "# Spec"})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "failed"
    assert body["tasks"]["first"]["status"] == "failed"
    assert "not registered" in body["tasks"]["first"]["error"]
    assert body["tasks"]["second"]["status"] == "skipped"
    # No LLM calls should have been made.
    assert fake_chat.calls == []


def test_run_independent_branches_still_run_after_failure(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    plan = _plan("p-mixed")
    plan["dag"]["tasks"] = [
        {
            "id": "good",
            "title": "good",
            "description": "",
            "agent_id": "scaffolder",
            "depends_on": [],
            "deliverables": [],
            "complexity": "small",
        },
        {
            "id": "bad",
            "title": "bad",
            "description": "",
            "agent_id": "ghost-agent",
            "depends_on": [],
            "deliverables": [],
            "complexity": "small",
        },
    ]
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="ok")],
            stop_reason="end_turn",
        )
    )
    res = job_client.post("/jobs/run", json={"plan": plan, "spec": "# Spec"})
    body = res.json()
    assert body["status"] == "failed"  # because one task failed
    assert body["tasks"]["good"]["status"] == "completed"
    assert body["tasks"]["bad"]["status"] == "failed"


# ---------------------------------------------------------------------------
# Phase 1 B2 — async job start + SSE polling endpoints
# ---------------------------------------------------------------------------


def test_start_job_returns_202_and_job_id(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )
    res = job_client.post("/jobs", json={"plan": _plan("p-async"), "spec": "# Spec"})
    assert res.status_code == 202, res.text
    body = res.json()
    assert "job_id" in body
    assert body["plan_id"] == "p-async"


def test_get_job_after_start_returns_state(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )
    start = job_client.post("/jobs", json={"plan": _plan("p-get"), "spec": "# Spec"})
    assert start.status_code == 202
    job_id = start.json()["job_id"]

    # BackgroundTask runs before client.post() returns, so job should be done.
    get = job_client.get(f"/jobs/{job_id}")
    assert get.status_code == 200
    body = get.json()
    assert body["job_id"] == job_id
    assert body["status"] in {"completed", "failed", "running", "pending"}


def test_get_job_404_unknown(job_client: TestClient) -> None:
    res = job_client.get("/jobs/does-not-exist")
    assert res.status_code == 404


def test_job_events_sse_streams_and_closes(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    """SSE endpoint should stream events and eventually close."""
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )
    # Start job — BackgroundTask completes during post(), so entry.done==True.
    start = job_client.post("/jobs", json={"plan": _plan("p-sse"), "spec": "# Spec"})
    assert start.status_code == 202
    job_id = start.json()["job_id"]

    # Read the SSE stream.
    with job_client.stream("GET", f"/jobs/{job_id}/events") as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        events: list[dict] = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

    assert len(events) >= 1
    final = events[-1]
    assert final["status"] in {"completed", "failed"}
    assert final["job_id"] == job_id


def test_download_job_returns_zip(
    job_client: TestClient, fake_chat: FakeChatClient, tmp_path: Path
) -> None:
    fake_chat.queue(
        ChatResponse(
            stop_reason="tool_use",
            content=[
                ChatContentBlock(
                    type="tool_use",
                    id="w1",
                    name="write_file",
                    input={"path": "hello.txt", "content": "hi"},
                )
            ],
        ),
        ChatResponse(
            content=[ChatContentBlock(type="text", text="wrote hello.txt")],
            stop_reason="end_turn",
        ),
    )

    start = job_client.post(
        "/jobs", json={"plan": _plan("p-zip"), "spec": "# Spec"}
    )
    assert start.status_code == 202
    job_id = start.json()["job_id"]

    # Poll until done (BackgroundTask already ran).
    state = job_client.get(f"/jobs/{job_id}").json()
    assert state["status"] in {"completed", "failed"}

    dl = job_client.get(f"/jobs/{job_id}/download")
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/zip"
    assert dl.headers["content-disposition"].endswith('.zip"')

    import io
    import zipfile

    buf = io.BytesIO(dl.content)
    with zipfile.ZipFile(buf) as zf:
        names = zf.namelist()
    # The workspace should at least contain PROJECT_GUIDE.md
    assert any("PROJECT_GUIDE.md" in n or "hello.txt" in n for n in names)


def test_job_with_open_pr_false_does_not_crash(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    """open_pr=False with no repo_id is a no-op and should not crash."""
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )
    res = job_client.post(
        "/jobs", json={"plan": _plan("p-pr"), "spec": "# Spec", "open_pr": False}
    )
    assert res.status_code == 202


def test_open_pr_sets_pr_url_on_job(
    job_client: TestClient,
    fake_chat: FakeChatClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When open_pr=True and push_branch_and_open_pr succeeds, pr_url is stored in the JobRun."""
    from unittest.mock import AsyncMock, patch

    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )

    import time
    from unittest.mock import MagicMock

    # Self-host PAT fallback: with no GitHub App configured + no
    # installation row, _resolve_github_token returns settings.github_token.
    monkeypatch.setenv("GITHUB_TOKEN", "fake-pat-for-test")
    get_settings.cache_clear()

    fake_pr_url = "https://github.com/owner/repo/pull/42"
    fake_repo = MagicMock()
    fake_repo.url = "https://github.com/owner/repo"

    with (
        patch("swarm_api.github.push_branch_and_open_pr", new=AsyncMock(return_value=fake_pr_url)),
        patch("swarm_api.routes.jobs._repo_store.get_repo", return_value=fake_repo),
    ):
        res = job_client.post(
            "/jobs",
            json={
                "plan": _plan("p-pr-url"),
                "spec": "# Spec",
                "open_pr": True,
                "pr_title": "Add feature",
                "repo_id": "r1",
            },
        )
        assert res.status_code == 202
        job_id = res.json()["job_id"]

        # Poll until terminal (background task runs in TestClient's event loop).
        for _ in range(20):
            state = job_client.get(f"/jobs/{job_id}").json()
            if state["status"] in {"completed", "failed"}:
                break
            time.sleep(0.05)

    assert state["pr_url"] == fake_pr_url


def test_list_jobs_returns_all(
    job_client: TestClient, fake_chat: FakeChatClient
) -> None:
    fake_chat.queue(
        ChatResponse(
            content=[ChatContentBlock(type="text", text="done")],
            stop_reason="end_turn",
        )
    )
    start = job_client.post("/jobs", json={"plan": _plan("p-list"), "spec": "# Spec"})
    assert start.status_code == 202
    job_id = start.json()["job_id"]

    state = job_client.get(f"/jobs/{job_id}").json()
    assert state["status"] in {"completed", "failed"}

    res = job_client.get("/jobs")
    assert res.status_code == 200
    jobs_list = res.json()
    assert isinstance(jobs_list, list)
    assert len(jobs_list) >= 1
    assert job_id in [j["job_id"] for j in jobs_list]
