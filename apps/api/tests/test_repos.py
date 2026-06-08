"""Tests for the /repos ingestion API."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def test_ingest_local_path_returns_202(client: TestClient, tmp_path: Path) -> None:
    # Create a minimal repo with a Python file
    (tmp_path / "main.py").write_text("def hello(): return 'world'\n")

    resp = client.post("/repos", json={"path": str(tmp_path)})
    assert resp.status_code == 202

    data = resp.json()
    assert data["status"] in ("pending", "ingesting", "ready")
    assert data["name"] == tmp_path.name
    assert data["path"] == str(tmp_path)
    assert "id" in data


def test_get_repo_returns_status(client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("class Foo: pass\n")

    post_resp = client.post("/repos", json={"path": str(tmp_path)})
    assert post_resp.status_code == 202
    repo_id = post_resp.json()["id"]

    get_resp = client.get(f"/repos/{repo_id}")
    assert get_resp.status_code == 200

    data = get_resp.json()
    assert data["id"] == repo_id
    assert data["status"] in ("pending", "ingesting", "ready", "failed")


def test_list_repos_includes_new_repo(client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("x = 1\n")

    post_resp = client.post("/repos", json={"path": str(tmp_path)})
    assert post_resp.status_code == 202
    repo_id = post_resp.json()["id"]

    list_resp = client.get("/repos")
    assert list_resp.status_code == 200

    repo_ids = [r["id"] for r in list_resp.json()]
    assert repo_id in repo_ids


def test_get_repo_404(client: TestClient) -> None:
    resp = client.get("/repos/nonexistent-repo-id")
    assert resp.status_code == 404


def test_ingest_missing_path_returns_400(client: TestClient, tmp_path: Path) -> None:
    resp = client.post("/repos", json={"path": str(tmp_path / "does_not_exist")})
    assert resp.status_code == 400


def test_ingest_no_path_or_url_returns_400(client: TestClient) -> None:
    resp = client.post("/repos", json={})
    assert resp.status_code == 400


def test_delete_repo(client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "file.py").write_text("pass\n")

    post_resp = client.post("/repos", json={"path": str(tmp_path)})
    assert post_resp.status_code == 202
    repo_id = post_resp.json()["id"]

    del_resp = client.delete(f"/repos/{repo_id}")
    assert del_resp.status_code == 204

    get_resp = client.get(f"/repos/{repo_id}")
    assert get_resp.status_code == 404


def test_delete_repo_404(client: TestClient) -> None:
    resp = client.delete("/repos/no-such-repo")
    assert resp.status_code == 404


# --- P1.6 — /repos/{id}/embed runs in the background ----------------------


def test_embed_returns_404_for_missing_repo(client: TestClient) -> None:
    resp = client.post("/repos/no-such-repo/embed")
    assert resp.status_code == 404


def test_embed_returns_400_without_openai_key(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Force the key resolver to return None regardless of what's actually
    # in the test environment — `get_settings()` is @lru_cached and may
    # have picked up a real OPENAI_API_KEY from the developer's .env
    # before the fixture cleared it.
    from swarm_api import embeddings as _embeddings

    async def _no_key(*args, **kwargs):
        return None

    monkeypatch.setattr(_embeddings, "resolve_openai_key", _no_key)

    (tmp_path / "main.py").write_text("def hello(): return 'world'\n")
    repo_id = client.post("/repos", json={"path": str(tmp_path)}).json()["id"]

    resp = client.post(f"/repos/{repo_id}/embed")
    assert resp.status_code == 400
    assert "OpenAI" in resp.json()["detail"]


def test_embed_returns_202_with_pending_count(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The endpoint must return 202 with a useful shape, not block on
    the embedding network call. (Previously this route ran the entire
    embedding pass synchronously inside the request handler — multi-minute
    for a real repo. P1.6.)
    """
    from swarm_api import embeddings as _embeddings

    async def _stub_key(*args, **kwargs):
        return "sk-test"

    async def _stub_embed(texts, *, api_key, **kwargs):
        return [[0.0] * 1536 for _ in texts]

    monkeypatch.setattr(_embeddings, "resolve_openai_key", _stub_key)
    monkeypatch.setattr(_embeddings, "embed_texts", _stub_embed)

    (tmp_path / "main.py").write_text("def hello(): return 'world'\n")
    repo_id = client.post("/repos", json={"path": str(tmp_path)}).json()["id"]

    resp = client.post(f"/repos/{repo_id}/embed")
    assert resp.status_code == 202
    body = resp.json()
    assert body["repo_id"] == repo_id
    assert body["status"] in ("started", "noop")
    assert "chunks_pending" in body
