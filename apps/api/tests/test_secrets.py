from __future__ import annotations

from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from swarm_api.config import get_settings
from swarm_api.main import create_app


@pytest.fixture
def secrets_client(monkeypatch, tmp_path) -> Iterator[TestClient]:
    """Client with a real master key + file-backed SQLite."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'sec.db'}")
    monkeypatch.setenv("SECRETS_MASTER_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_put_list_delete_roundtrip(secrets_client: TestClient) -> None:
    # Initially empty.
    r = secrets_client.get("/secrets")
    assert r.status_code == 200
    assert r.json() == []

    # Put one.
    r = secrets_client.post(
        "/secrets", json={"name": "anthropic_api_key", "value": "sk-abc123"}
    )
    assert r.status_code == 204

    # List shows the name, not the value.
    r = secrets_client.get("/secrets")
    assert r.json() == ["anthropic_api_key"]

    # Update overwrites cleanly.
    r = secrets_client.post(
        "/secrets", json={"name": "anthropic_api_key", "value": "sk-new"}
    )
    assert r.status_code == 204
    r = secrets_client.get("/secrets")
    assert r.json() == ["anthropic_api_key"]  # still one row, not two

    # Delete.
    r = secrets_client.delete("/secrets/anthropic_api_key")
    assert r.status_code == 204
    r = secrets_client.get("/secrets")
    assert r.json() == []


def test_delete_unknown_returns_404(secrets_client: TestClient) -> None:
    r = secrets_client.delete("/secrets/never_set")
    assert r.status_code == 404


def test_put_refuses_when_master_key_missing(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'sec.db'}")
    monkeypatch.setenv("SECRETS_MASTER_KEY", "")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        r = c.post("/secrets", json={"name": "x", "value": "y"})
        assert r.status_code == 503
        assert "SECRETS_MASTER_KEY" in r.json()["detail"]
    get_settings.cache_clear()


async def test_decrypt_for_use_roundtrip(tmp_path) -> None:
    """Service-internal: a secret put via API should decrypt back to the
    original plaintext via decrypt_for_use."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from swarm_api import secrets_store
    from swarm_api.db import SOLO_WORKSPACE_ID, Base, ensure_solo_tenancy

    key = Fernet.generate_key().decode()
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'svc.db'}"
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    await ensure_solo_tenancy(factory)

    await secrets_store.put_secret(
        factory,
        workspace_id=SOLO_WORKSPACE_ID,
        name="anthropic_api_key",
        value="sk-roundtrip",
        master_key=key,
    )

    got = await secrets_store.decrypt_for_use(
        factory,
        workspace_id=SOLO_WORKSPACE_ID,
        name="anthropic_api_key",
        master_key=key,
    )
    assert got == "sk-roundtrip"

    missing = await secrets_store.decrypt_for_use(
        factory,
        workspace_id=SOLO_WORKSPACE_ID,
        name="never_set",
        master_key=key,
    )
    assert missing is None

    await engine.dispose()
