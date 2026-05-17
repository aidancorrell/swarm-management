"""Tests for /agents endpoints using the loaded built-in registry."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import FakeProvider


def test_list_includes_architect(client: TestClient) -> None:
    res = client.get("/agents")
    assert res.status_code == 200
    agents = res.json()
    ids = [a["id"] for a in agents]
    assert "architect" in ids


def test_get_architect_returns_definition(client: TestClient) -> None:
    res = client.get("/agents/architect")
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == "architect"
    assert body["cost_tier"] == "premium"
    assert body["model"]["preferred"] == "claude-opus-4-7"
    # architect uses opus-4-7 which rejects temperature; field is absent.
    assert body["model"]["temperature"] is None


def test_get_unknown_agent_404(client: TestClient) -> None:
    res = client.get("/agents/does-not-exist")
    assert res.status_code == 404


def test_run_architect_streams_chunks(
    client_with_fake_provider: TestClient, fake_provider: FakeProvider
) -> None:
    fake_provider.returns("# Summary\n", "It's a TODO app.")

    res = client_with_fake_provider.post(
        "/agents/architect/run",
        json={"prompt": "build me a todo app"},
    )
    assert res.status_code == 200
    assert res.text == "# Summary\nIt's a TODO app."

    assert len(fake_provider.calls) == 1
    call = fake_provider.calls[0]
    assert call["model"] == "claude-opus-4-7"
    # architect uses opus-4-7 which rejects temperature; not sent.
    assert "temperature" not in call
    assert call["messages"] == [{"role": "user", "content": "build me a todo app"}]
    # System prompt is loaded from disk and passed through.
    assert isinstance(call["system"], str)
    assert "architect" in call["system"].lower()


def test_run_unknown_agent_404(
    client_with_fake_provider: TestClient,
) -> None:
    res = client_with_fake_provider.post(
        "/agents/nope/run", json={"prompt": "anything"}
    )
    assert res.status_code == 404


def test_run_requires_prompt(client_with_fake_provider: TestClient) -> None:
    res = client_with_fake_provider.post("/agents/architect/run", json={"prompt": ""})
    assert res.status_code == 422
