"""Tests for the workspace-aware auth context.

Solo mode covers backwards compat for self-host installs (no
AUTH_SECRET set). The JWT mode tests boot a fresh API with AUTH_SECRET
in place, seed users + memberships, and verify workspace isolation.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from swarm_api.config import get_settings
from swarm_api.db import (
    Base,
    MembershipRecord,
    OrgRecord,
    UserRecord,
    WorkspaceRecord,
)
from swarm_api.main import create_app


def test_solo_mode_passes_without_token(client: TestClient) -> None:
    # No AUTH_SECRET set in the default test fixture -> solo mode.
    response = client.get("/jobs")
    assert response.status_code == 200


@pytest.fixture
def jwt_client(monkeypatch, tmp_path) -> Iterator[tuple[TestClient, str]]:
    """Spin up the API in JWT mode with a known secret + seeded users.

    Uses a file-backed SQLite so the pre-seed connection and the
    TestClient connections see the same DB (in-memory SQLite is
    per-connection unless shared explicitly).
    """
    import asyncio

    secret = "test-secret-do-not-use-in-prod-long-enough"
    db_path = tmp_path / "auth.db"
    db_url = f"sqlite+aiosqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("AUTH_SECRET", secret)
    get_settings.cache_clear()

    async def seed() -> None:
        engine = create_async_engine(db_url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        now = datetime.now(UTC)
        async with factory() as session:
            session.add_all(
                [
                    UserRecord(id="user-a", github_login="a", created_at=now),
                    UserRecord(id="user-b", github_login="b", created_at=now),
                    OrgRecord(
                        id="org-a", slug="org-a", display_name="A", created_at=now
                    ),
                    OrgRecord(
                        id="org-b", slug="org-b", display_name="B", created_at=now
                    ),
                    WorkspaceRecord(
                        id="ws-a", org_id="org-a", name="default", created_at=now
                    ),
                    WorkspaceRecord(
                        id="ws-b", org_id="org-b", name="default", created_at=now
                    ),
                    MembershipRecord(
                        id="m-a",
                        user_id="user-a",
                        org_id="org-a",
                        role="owner",
                        created_at=now,
                    ),
                    MembershipRecord(
                        id="m-b",
                        user_id="user-b",
                        org_id="org-b",
                        role="owner",
                        created_at=now,
                    ),
                ]
            )
            await session.commit()
        await engine.dispose()

    asyncio.new_event_loop().run_until_complete(seed())

    app = create_app()
    with TestClient(app) as c:
        yield c, secret
    get_settings.cache_clear()


def _token(secret: str, sub: str, **extra: Any) -> str:
    payload = {"sub": sub, "aud": "swarm-api", **extra}
    return jwt.encode(payload, secret, algorithm="HS256")


def test_jwt_mode_rejects_missing_token(jwt_client) -> None:
    client, _secret = jwt_client
    response = client.get("/jobs")
    assert response.status_code == 401
    assert "missing bearer token" in response.json()["detail"]


def test_jwt_mode_rejects_bad_signature(jwt_client) -> None:
    client, _secret = jwt_client
    bad = _token("wrong-secret", "user-a")
    response = client.get("/jobs", headers={"Authorization": f"Bearer {bad}"})
    assert response.status_code == 401


def test_jwt_mode_rejects_unknown_user(jwt_client) -> None:
    client, secret = jwt_client
    tok = _token(secret, "ghost-user")
    response = client.get("/jobs", headers={"Authorization": f"Bearer {tok}"})
    assert response.status_code == 403


def test_jwt_mode_rejects_non_member_workspace(jwt_client) -> None:
    client, secret = jwt_client
    tok = _token(secret, "user-a")
    # user-a is in org-a, asking for ws-b which lives in org-b -> 403
    response = client.get(
        "/jobs",
        headers={"Authorization": f"Bearer {tok}", "X-Workspace-Id": "ws-b"},
    )
    assert response.status_code == 403


def test_jwt_mode_accepts_member_workspace(jwt_client) -> None:
    client, secret = jwt_client
    tok = _token(secret, "user-a")
    response = client.get(
        "/jobs",
        headers={"Authorization": f"Bearer {tok}", "X-Workspace-Id": "ws-a"},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_jwt_mode_falls_back_to_first_workspace(jwt_client) -> None:
    client, secret = jwt_client
    tok = _token(secret, "user-a")
    # No X-Workspace-Id header -> server picks user's first membership/workspace.
    response = client.get("/jobs", headers={"Authorization": f"Bearer {tok}"})
    assert response.status_code == 200
