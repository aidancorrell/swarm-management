"""Shared pytest fixtures for the API."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator, Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from swarm_api.config import get_settings
from swarm_api.deps import get_provider
from swarm_api.main import create_app
from swarm_core.providers import Message


class FakeProvider:
    """Capture-and-replay provider for endpoint tests.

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


@pytest.fixture
def client() -> Iterator[TestClient]:
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def client_with_fake_provider(
    client: TestClient, fake_provider: FakeProvider
) -> Iterator[TestClient]:
    client.app.dependency_overrides[get_provider] = lambda: fake_provider
    try:
        yield client
    finally:
        client.app.dependency_overrides.pop(get_provider, None)
