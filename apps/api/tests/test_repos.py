"""Tests for the /repos ingestion API."""

from __future__ import annotations

from pathlib import Path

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
