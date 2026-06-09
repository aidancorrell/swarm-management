"""P1.5 — verify the in-process token-bucket rate limiter.

Exercises the limiter directly (unit-style) and one route integration
to confirm a 429 actually fires.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from swarm_api.rate_limit import (
    JOBS_FROM_PROMPT_LIMITER,
    WEBHOOK_LIMITER,
    RateLimiter,
)


async def test_limiter_allows_burst_then_throttles() -> None:
    limiter = RateLimiter.per_minute(
        "test", requests_per_minute=60, burst=3
    )
    # First three consume freely.
    assert await limiter.try_consume("alice") == 0.0
    assert await limiter.try_consume("alice") == 0.0
    assert await limiter.try_consume("alice") == 0.0
    # Fourth is throttled — refill rate is 1/sec so wait is around 1s.
    wait = await limiter.try_consume("alice")
    assert wait > 0
    assert wait < 2.0


async def test_limiter_isolates_keys() -> None:
    limiter = RateLimiter.per_minute(
        "test", requests_per_minute=60, burst=1
    )
    assert await limiter.try_consume("alice") == 0.0
    # alice is throttled now, but bob has his own bucket.
    assert (await limiter.try_consume("alice")) > 0
    assert await limiter.try_consume("bob") == 0.0


async def test_limiter_reset_clears_state() -> None:
    limiter = RateLimiter.per_minute(
        "test", requests_per_minute=60, burst=1
    )
    await limiter.try_consume("alice")
    assert (await limiter.try_consume("alice")) > 0
    limiter.reset()
    assert await limiter.try_consume("alice") == 0.0


async def test_disabled_env_short_circuits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SWARM_RATE_LIMIT_DISABLED", "1")
    limiter = RateLimiter.per_minute(
        "test", requests_per_minute=60, burst=1
    )
    # Should never throttle even past burst.
    for _ in range(5):
        assert await limiter.try_consume("alice") == 0.0


def test_from_prompt_returns_429_after_burst(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end: hit /jobs/from-prompt enough times to exhaust the
    burst, expect a 429 with Retry-After.

    We mock the auto-pipeline to a no-op so the background task doesn't
    try to actually run a real architect/planner/orchestrator chain.
    We also override `get_provider_registry` so the route doesn't 503
    in CI environments that don't set provider keys — the rate-limit
    gate is what we're exercising, not the upstream LLM client.
    """
    from swarm_api import auto_pipeline as _auto_pipeline
    from swarm_api.deps import get_provider_registry
    from swarm_core.providers import ProviderRegistry

    async def _noop_pipeline(**kwargs):
        return None

    monkeypatch.setattr(_auto_pipeline, "run_full_pipeline", _noop_pipeline)
    client.app.dependency_overrides[get_provider_registry] = lambda: ProviderRegistry()

    # Override the module-level limiter for a small, deterministic test
    # window. The autouse `_reset_rate_limiters` fixture wipes buckets,
    # but the burst/rate are class attributes — restore in `finally`.
    original_burst = JOBS_FROM_PROMPT_LIMITER.burst
    original_rate = JOBS_FROM_PROMPT_LIMITER.rate_per_second
    JOBS_FROM_PROMPT_LIMITER.burst = 2
    JOBS_FROM_PROMPT_LIMITER.rate_per_second = 0.01  # ~0.6/min, no refill mid-test
    JOBS_FROM_PROMPT_LIMITER.reset()
    try:
        # First two should pass (return 202).
        for _ in range(2):
            resp = client.post("/jobs/from-prompt", json={"prompt": "x"})
            assert resp.status_code == 202

        # Third should be throttled.
        resp = client.post("/jobs/from-prompt", json={"prompt": "x"})
        assert resp.status_code == 429
        assert "rate limit" in resp.json()["detail"].lower()
        assert "retry-after" in {k.lower() for k in resp.headers}
    finally:
        JOBS_FROM_PROMPT_LIMITER.burst = original_burst
        JOBS_FROM_PROMPT_LIMITER.rate_per_second = original_rate
        WEBHOOK_LIMITER.reset()
        client.app.dependency_overrides.pop(get_provider_registry, None)


def test_github_webhook_returns_429_after_burst(client: TestClient) -> None:
    """End-to-end: hit /github/webhook enough times to exhaust the
    burst, expect a 429 with Retry-After.

    Requests inside the burst will 503 (the App webhook secret isn't
    configured in tests), but a 503 is NOT a rate-limit refusal — it
    happens inside the handler, after the rate-limit dependency
    already let the request through. So the burst still ticks down.
    """
    original_burst = WEBHOOK_LIMITER.burst
    original_rate = WEBHOOK_LIMITER.rate_per_second
    WEBHOOK_LIMITER.burst = 2
    WEBHOOK_LIMITER.rate_per_second = 0.01
    WEBHOOK_LIMITER.reset()
    try:
        # First two consume burst. The handler 503s (no webhook secret),
        # but that doesn't mean the limiter didn't fire.
        for _ in range(2):
            resp = client.post(
                "/github/webhook",
                json={},
                headers={
                    "X-GitHub-Event": "ping",
                    "X-Hub-Signature-256": "sha256=invalid",
                },
            )
            assert resp.status_code in (503, 401)  # NOT 429 yet

        # Third trips the rate-limit gate.
        resp = client.post(
            "/github/webhook",
            json={},
            headers={
                "X-GitHub-Event": "ping",
                "X-Hub-Signature-256": "sha256=invalid",
            },
        )
        assert resp.status_code == 429
        assert "rate limit" in resp.json()["detail"].lower()
        assert "retry-after" in {k.lower() for k in resp.headers}
    finally:
        WEBHOOK_LIMITER.burst = original_burst
        WEBHOOK_LIMITER.rate_per_second = original_rate
