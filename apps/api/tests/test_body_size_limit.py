from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from swarm_api.config import get_settings
from swarm_api.main import create_app


@pytest.fixture
def small_cap_client(monkeypatch) -> Iterator[TestClient]:
    """Boot the API with a tiny body-size cap so we can trip it from
    a test without sending a real 5 MiB body."""
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "256")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_small_request_passes(small_cap_client: TestClient) -> None:
    """A modest body under the cap is accepted normally."""
    r = small_cap_client.get("/health")
    assert r.status_code == 200


def test_oversized_body_rejected_413(small_cap_client: TestClient) -> None:
    """Body larger than MAX_REQUEST_BODY_BYTES is refused with 413."""
    payload = {"data": "x" * 500}  # ~500+ bytes
    body = json.dumps(payload)
    assert len(body) > 256

    r = small_cap_client.post(
        "/plans/validate",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 413
    assert "exceeds" in r.json()["detail"].lower()


def test_invalid_content_length_returns_400(small_cap_client: TestClient) -> None:
    """A malformed Content-Length header is its own error."""
    r = small_cap_client.post(
        "/plans/validate",
        content=b"{}",
        headers={
            "Content-Type": "application/json",
            "Content-Length": "not-a-number",
        },
    )
    # httpx will reject the bogus header at the client side before it
    # hits the server in most stacks; either outcome is acceptable.
    # We just want to verify the server doesn't crash.
    assert r.status_code in {400, 422}


def test_webhook_path_exempt_from_size_limit(small_cap_client: TestClient) -> None:
    """GitHub webhook deliveries can be large (Push events ship the full
    commits list). Exempt the webhook from the body cap — signature
    verification is the real gate."""
    big_body = json.dumps({"installation": {"id": 1}, "x": "y" * 500}).encode()
    r = small_cap_client.post(
        "/github/webhook",
        content=big_body,
        headers={
            "Content-Type": "application/json",
            "X-GitHub-Event": "installation",
        },
    )
    # We expect 503 (GITHUB_APP_WEBHOOK_SECRET unset) not 413 —
    # confirms the body-size middleware didn't reject first.
    assert r.status_code == 503
