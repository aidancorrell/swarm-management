from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from swarm_api import github_app
from swarm_api.config import get_settings
from swarm_api.main import create_app


def _generate_rsa_pem() -> str:
    """A throwaway RSA key for testing JWT signing/verification."""
    key = rsa.generate_private_key(
        public_exponent=65537, key_size=2048, backend=default_backend()
    )
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return pem.decode()


def test_mint_app_jwt_round_trip() -> None:
    pem = _generate_rsa_pem()
    token = github_app.mint_app_jwt("12345", pem)

    # Decode the JWT against the public key derived from the PEM.
    private_key = serialization.load_pem_private_key(pem.encode(), password=None)
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    decoded = jwt.decode(token, public_pem, algorithms=["RS256"])
    assert decoded["iss"] == "12345"
    assert decoded["iat"] <= time.time()
    assert decoded["exp"] > time.time()


def test_mint_app_jwt_requires_config() -> None:
    with pytest.raises(github_app.GitHubAppError):
        github_app.mint_app_jwt("", "anything")
    with pytest.raises(github_app.GitHubAppError):
        github_app.mint_app_jwt("12345", "")


def test_github_app_info_unconfigured(client: TestClient) -> None:
    """When GITHUB_APP_NAME is empty, /github/app reports unconfigured."""
    r = client.get("/github/app")
    assert r.status_code == 200
    body = r.json()
    assert body["configured"] is False
    assert body["install_url"] is None


def test_github_app_info_configured(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'gh.db'}")
    monkeypatch.setenv("GITHUB_APP_NAME", "swarm-test")
    monkeypatch.setenv("GITHUB_APP_ID", "12345")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", _generate_rsa_pem())
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        r = c.get("/github/app")
        assert r.status_code == 200
        body = r.json()
        assert body["configured"] is True
        assert body["app_name"] == "swarm-test"
        assert "github.com/apps/swarm-test/installations/new" in body["install_url"]
    get_settings.cache_clear()


def test_webhook_rejects_missing_signature(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'gh.db'}")
    monkeypatch.setenv("GITHUB_APP_WEBHOOK_SECRET", "hunter2")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        r = c.post("/github/webhook", json={"hello": "world"})
        assert r.status_code == 401
    get_settings.cache_clear()


def test_webhook_accepts_valid_signature(monkeypatch, tmp_path) -> None:
    import hashlib
    import hmac
    import json

    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'gh.db'}")
    monkeypatch.setenv("GITHUB_APP_WEBHOOK_SECRET", "hunter2")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        body = json.dumps({"action": "opened"}).encode()
        sig = (
            "sha256="
            + hmac.new(b"hunter2", body, hashlib.sha256).hexdigest()
        )
        r = c.post(
            "/github/webhook",
            content=body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Event": "issues",
                "Content-Type": "application/json",
            },
        )
        assert r.status_code == 204
    get_settings.cache_clear()


def test_webhook_503_when_secret_missing(client: TestClient) -> None:
    """Without GITHUB_APP_WEBHOOK_SECRET, the webhook route refuses
    rather than silently accepting unverified payloads."""
    r = client.post("/github/webhook", json={})
    assert r.status_code == 503


def test_webhook_installation_suspend_marks_row(monkeypatch, tmp_path) -> None:
    """installation.suspend webhook flips suspended_at on the row."""
    import asyncio
    import hashlib
    import hmac
    import json
    from datetime import UTC, datetime

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import (
        async_sessionmaker,
        create_async_engine,
    )
    from swarm_api.db import Base, GitHubInstallationRecord

    db_url = f"sqlite+aiosqlite:///{tmp_path / 'gh.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("GITHUB_APP_WEBHOOK_SECRET", "hunter2")
    get_settings.cache_clear()

    async def seed() -> None:
        engine = create_async_engine(db_url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        from swarm_api.db import ensure_solo_tenancy

        await ensure_solo_tenancy(factory)
        now = datetime.now(UTC)
        async with factory() as session:
            session.add(
                GitHubInstallationRecord(
                    id="gh_test",
                    workspace_id="solo-default",
                    github_installation_id="555",
                    account_login="acme",
                    account_type="Organization",
                    suspended_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            await session.commit()
        await engine.dispose()

    asyncio.new_event_loop().run_until_complete(seed())

    app = create_app()
    with TestClient(app) as c:
        body = json.dumps(
            {"action": "suspend", "installation": {"id": 555}}
        ).encode()
        sig = (
            "sha256="
            + hmac.new(b"hunter2", body, hashlib.sha256).hexdigest()
        )
        r = c.post(
            "/github/webhook",
            content=body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Event": "installation",
                "Content-Type": "application/json",
            },
        )
        assert r.status_code == 204

    # Verify the row was suspended.
    async def check() -> None:
        engine = create_async_engine(db_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            row = (
                await session.execute(
                    select(GitHubInstallationRecord).where(
                        GitHubInstallationRecord.github_installation_id == "555"
                    )
                )
            ).scalars().first()
            assert row is not None
            assert row.suspended_at is not None
        await engine.dispose()

    asyncio.new_event_loop().run_until_complete(check())
    get_settings.cache_clear()
