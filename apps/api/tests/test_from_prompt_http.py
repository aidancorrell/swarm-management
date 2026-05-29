"""HTTP-level test for `POST /jobs/from-prompt`.

`test_auto_pipeline_e2e.py` exercises `run_full_pipeline` directly.
This module pokes the same path through the route handler so the
auth + request-id middleware + dependency-injection wiring all get
covered.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from swarm_api import store as _store_mod
from swarm_api.config import get_settings
from swarm_api.deps import get_provider_registry
from swarm_api.main import create_app
from swarm_core.providers import Message, ProviderRegistry


class _QueuedProvider:
    """Same as the e2e test fixture — duplicated here to keep the test
    file self-contained."""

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
def from_prompt_client(monkeypatch, tmp_path) -> Iterator[tuple[TestClient, _QueuedProvider]]:
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("JOBS_DIR", str(tmp_path / "jobs"))
    get_settings.cache_clear()
    _store_mod.clear()

    app = create_app()
    provider = _QueuedProvider()
    registry = ProviderRegistry()
    registry._streaming["anthropic"] = provider  # type: ignore[arg-type]
    app.dependency_overrides[get_provider_registry] = lambda: registry

    with TestClient(app) as c:
        yield c, provider
    app.dependency_overrides.clear()
    _store_mod.clear()
    get_settings.cache_clear()


def _wait_for_terminal_job(client: TestClient, max_seconds: float = 5.0) -> dict:
    deadline = time.time() + max_seconds
    while time.time() < deadline:
        resp = client.get("/jobs")
        if resp.status_code == 200 and resp.json():
            job = resp.json()[0]
            if job["status"] in {"completed", "failed", "cancelled"}:
                return job
        time.sleep(0.05)
    raise AssertionError("no terminal job appeared within timeout")


def test_from_prompt_returns_202_and_workspace_id(from_prompt_client) -> None:
    client, provider = from_prompt_client
    # Queue a planner-bad-json so the pipeline fails quickly without
    # needing tool responses.
    provider.queue("# Spec\n")
    provider.queue("garbage not json")

    r = client.post("/jobs/from-prompt", json={"prompt": "do something"})
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "accepted"
    assert body["workspace_id"] == "solo-default"

    final = _wait_for_terminal_job(client)
    assert final["status"] == "failed"
    assert "planner failed" in (final["error"] or "").lower()


def test_from_prompt_persists_spec_and_plan_on_failure(from_prompt_client) -> None:
    """Even when the pipeline fails late, the architect spec it did
    produce should be available via /jobs/<id>/spec."""
    client, provider = from_prompt_client
    provider.queue("# This Spec\n\nis the spec.\n")
    provider.queue("not parseable as json")  # planner fails here

    client.post("/jobs/from-prompt", json={"prompt": "x"})
    final = _wait_for_terminal_job(client)

    spec_resp = client.get(f"/jobs/{final['job_id']}/spec")
    assert spec_resp.status_code == 200
    assert "This Spec" in spec_resp.text


def test_from_prompt_falls_back_to_default_workspace_dir(from_prompt_client) -> None:
    """When target_dir isn't supplied, the workspace lands under
    JOBS_DIR/<job_id>."""
    client, provider = from_prompt_client
    provider.queue("# Spec\n")
    provider.queue("definitely not json")

    client.post("/jobs/from-prompt", json={"prompt": "x"})
    final = _wait_for_terminal_job(client)

    ws = final.get("workspace") or ""
    # JOBS_DIR was monkeypatched to tmp_path/"jobs" in the fixture.
    # The workspace path should descend from there.
    assert "jobs/" in ws
    assert Path(ws).is_absolute()
