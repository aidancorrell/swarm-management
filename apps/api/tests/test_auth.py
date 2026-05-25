"""Tests for API key middleware."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from swarm_api.config import get_settings
from swarm_api.main import create_app


@pytest.fixture
def auth_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("API_KEY", "test-secret-key")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
def open_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_no_key_returns_401(auth_client: TestClient) -> None:
    res = auth_client.get("/agents")
    assert res.status_code == 401


def test_wrong_key_returns_401(auth_client: TestClient) -> None:
    res = auth_client.get("/agents", headers={"X-API-Key": "wrong"})
    assert res.status_code == 401


def test_correct_key_passes(auth_client: TestClient) -> None:
    res = auth_client.get("/agents", headers={"X-API-Key": "test-secret-key"})
    assert res.status_code == 200


def test_bearer_token_passes(auth_client: TestClient) -> None:
    res = auth_client.get("/agents", headers={"Authorization": "Bearer test-secret-key"})
    assert res.status_code == 200


def test_health_exempt_from_auth(auth_client: TestClient) -> None:
    res = auth_client.get("/health")
    assert res.status_code == 200


def test_no_auth_when_api_key_empty(open_client: TestClient) -> None:
    res = open_client.get("/agents")
    assert res.status_code == 200
