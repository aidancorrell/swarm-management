"""Shared pytest fixtures for the API."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from swarm_api.config import get_settings
from swarm_api.deps import get_provider_registry
from swarm_api.main import create_app
from swarm_core.providers import Message, ProviderRegistry


class FakeProvider:
    """Capture-and-replay streaming provider for endpoint tests.

    Use `.returns(*chunks)` to set what `complete()` should stream; inspect
    `.calls` afterwards to assert on model id, system prompt, kwargs, etc.
    """

    def __init__(self) -> None:
        self.chunks: list[str] = []
        self.calls: list[dict[str, Any]] = []

    def returns(self, *chunks: str) -> FakeProvider:
        self.chunks = list(chunks)
        return self

    async def complete(
        self,
        messages: Sequence[Message],
        model: str,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        self.calls.append(
            {"messages": list(messages), "model": model, **kwargs},
        )
        for c in self.chunks:
            yield c


def _make_fake_registry(provider: FakeProvider) -> ProviderRegistry:
    """Wrap a FakeProvider in a ProviderRegistry for dependency override."""
    registry = ProviderRegistry()
    registry._streaming["anthropic"] = provider  # type: ignore[arg-type]
    return registry


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> Iterator[None]:
    """Clear per-IP rate-limit buckets between tests so state from one
    test doesn't bleed into the next. The limiter itself stays active —
    set `SWARM_RATE_LIMIT_DISABLED=1` to bypass entirely.
    """
    from swarm_api.rate_limit import (
        JOBS_FROM_PROMPT_LIMITER,
        WEBHOOK_LIMITER,
    )

    JOBS_FROM_PROMPT_LIMITER.reset()
    WEBHOOK_LIMITER.reset()
    yield
    JOBS_FROM_PROMPT_LIMITER.reset()
    WEBHOOK_LIMITER.reset()


@pytest.fixture
def client(monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def client_with_fake_provider(
    client: TestClient, fake_provider: FakeProvider
) -> Iterator[TestClient]:
    fake_registry = _make_fake_registry(fake_provider)
    client.app.dependency_overrides[get_provider_registry] = lambda: fake_registry
    try:
        yield client
    finally:
        client.app.dependency_overrides.pop(get_provider_registry, None)
