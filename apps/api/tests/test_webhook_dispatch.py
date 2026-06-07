"""Tests for the /github/webhook dispatch logic.

Installation lifecycle (deleted/suspend/unsuspend) is covered in
`test_github_app.py`. This module focuses on the `@swarm`-mention
dispatch path: which payloads trigger a pipeline run, which don't,
and what happens when there's no installation linked to a workspace.

Pipeline execution is mocked — we're testing routing, not the
auto-pipeline (which has its own e2e tests).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from swarm_api.config import get_settings
from swarm_api.db import (
    Base,
    GitHubInstallationRecord,
    ensure_solo_tenancy,
)
from swarm_api.main import create_app

WEBHOOK_SECRET = "test-webhook-secret-not-real"


def _sign(body: bytes) -> str:
    return "sha256=" + hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()


def _post_webhook(client: TestClient, event: str, payload: dict) -> int:
    body = json.dumps(payload).encode()
    r = client.post(
        "/github/webhook",
        content=body,
        headers={
            "X-Hub-Signature-256": _sign(body),
            "X-GitHub-Event": event,
            "Content-Type": "application/json",
        },
    )
    return r.status_code


@pytest.fixture
def webhook_client(monkeypatch, tmp_path) -> Iterator[TestClient]:
    """Boot the API in a configuration where the webhook receiver works
    AND there's an installation linked to the solo workspace."""
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'wh.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("GITHUB_APP_WEBHOOK_SECRET", WEBHOOK_SECRET)
    # A provider must be configured for the background dispatch to reach
    # the (mocked) pipeline — the registry 503s with no provider set.
    # The key is never used: run_full_pipeline is patched out.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    get_settings.cache_clear()

    async def seed() -> None:
        engine = create_async_engine(db_url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        await ensure_solo_tenancy(factory)
        now = datetime.now(UTC)
        async with factory() as session:
            session.add(
                GitHubInstallationRecord(
                    id="gh_test",
                    workspace_id="solo-default",
                    github_installation_id="42",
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
        yield c
    get_settings.cache_clear()


def _issue_comment_payload(body: str, installation_id: int = 42) -> dict:
    return {
        "action": "created",
        "installation": {"id": installation_id},
        "repository": {"full_name": "acme/test"},
        "issue": {"number": 7},
        "comment": {"body": body},
    }


def _pr_review_comment_payload(body: str, installation_id: int = 42) -> dict:
    return {
        "action": "created",
        "installation": {"id": installation_id},
        "repository": {"full_name": "acme/test"},
        "pull_request": {"number": 9},
        "comment": {"body": body},
    }


def test_issue_comment_with_swarm_mention_dispatches(webhook_client) -> None:
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        status = _post_webhook(
            webhook_client,
            "issue_comment",
            _issue_comment_payload("@swarm fix this bug"),
        )
        assert status == 204

        # Background task dispatch happens via asyncio.create_task —
        # give the loop a tick so the task starts before we assert.
        asyncio.run(asyncio.sleep(0.05))

    # Pipeline got called with the prompt extracted from the comment.
    assert fake.await_count == 1, fake.await_args_list
    kwargs = fake.await_args.kwargs
    assert kwargs["prompt"] == "fix this bug"
    assert kwargs["workspace_id"] == "solo-default"


def test_issue_comment_without_swarm_mention_skipped(webhook_client) -> None:
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        status = _post_webhook(
            webhook_client,
            "issue_comment",
            _issue_comment_payload("just a regular comment, no bot mention"),
        )
        assert status == 204
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 0


def test_pr_review_comment_with_swarm_mention_dispatches(webhook_client) -> None:
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        status = _post_webhook(
            webhook_client,
            "pull_request_review_comment",
            _pr_review_comment_payload("@swarm address this please"),
        )
        assert status == 204
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 1
    assert fake.await_args.kwargs["prompt"] == "address this please"


def test_issue_comment_non_created_action_ignored(webhook_client) -> None:
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        body = json.dumps(
            {
                "action": "deleted",
                "installation": {"id": 42},
                "repository": {"full_name": "acme/test"},
                "issue": {"number": 7},
                "comment": {"body": "@swarm do something"},
            }
        ).encode()
        r = webhook_client.post(
            "/github/webhook",
            content=body,
            headers={
                "X-Hub-Signature-256": _sign(body),
                "X-GitHub-Event": "issue_comment",
                "Content-Type": "application/json",
            },
        )
        assert r.status_code == 204
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 0


def test_swarm_mention_without_installation_ignored(webhook_client) -> None:
    """Comment from an installation not linked to any workspace doesn't
    spawn a job. (Otherwise random GitHub orgs could trigger compute.)"""
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        status = _post_webhook(
            webhook_client,
            "issue_comment",
            _issue_comment_payload(
                "@swarm do a thing", installation_id=9999  # not seeded
            ),
        )
        assert status == 204
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 0


def test_swarm_mention_case_insensitive(webhook_client) -> None:
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        _post_webhook(
            webhook_client,
            "issue_comment",
            _issue_comment_payload("@SWARM fix the build"),
        )
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 1
    assert fake.await_args.kwargs["prompt"] == "fix the build"


def test_bad_signature_skips_dispatch(webhook_client) -> None:
    """Even with a perfect @swarm payload, a bad HMAC blocks dispatch."""
    fake = AsyncMock()
    with patch(
        "swarm_api.routes.github.auto_pipeline.run_full_pipeline",
        new=fake,
    ):
        body = json.dumps(_issue_comment_payload("@swarm hello")).encode()
        r = webhook_client.post(
            "/github/webhook",
            content=body,
            headers={
                "X-Hub-Signature-256": "sha256=deadbeef",
                "X-GitHub-Event": "issue_comment",
                "Content-Type": "application/json",
            },
        )
        assert r.status_code == 401
        asyncio.run(asyncio.sleep(0.05))

    assert fake.await_count == 0
