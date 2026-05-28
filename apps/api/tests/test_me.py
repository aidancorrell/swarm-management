from fastapi.testclient import TestClient


def test_me_solo_mode(client: TestClient) -> None:
    r = client.get("/me")
    assert r.status_code == 200
    body = r.json()
    assert body["is_solo"] is True
    assert body["user_id"] == "solo-user"
    assert body["active_workspace_id"] == "solo-default"
    assert body["role"] == "owner"


def test_workspaces_solo_returns_default(client: TestClient) -> None:
    r = client.get("/workspaces")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["id"] == "solo-default"
    assert body[0]["role"] == "owner"
