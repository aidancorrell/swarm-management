from __future__ import annotations

import httpx
import pytest
from swarm_api.embeddings import (
    EmbeddingError,
    embed_query,
    embed_texts,
)


def _mock_transport(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=5.0)


async def test_embed_texts_returns_vectors_in_order() -> None:
    """Verify we sort by `index` so vectors line up with input texts even
    if OpenAI returns them out of order."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = httpx.Response(
            200,
            json={
                "object": "list",
                "data": [
                    # Deliberately reversed to exercise the sort.
                    {"index": 1, "embedding": [0.2, 0.2, 0.2]},
                    {"index": 0, "embedding": [0.1, 0.1, 0.1]},
                ],
                "model": "text-embedding-3-small",
            },
        )
        return body

    async with _mock_transport(handler) as client:
        vectors = await embed_texts(
            ["a", "b"], api_key="sk-test", client=client
        )
    assert vectors == [[0.1, 0.1, 0.1], [0.2, 0.2, 0.2]]


async def test_embed_texts_raises_without_key() -> None:
    with pytest.raises(EmbeddingError, match="no OpenAI API key"):
        await embed_texts(["a"], api_key="")


async def test_embed_texts_raises_on_non_200() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="rate limited")

    async with _mock_transport(handler) as client:
        with pytest.raises(EmbeddingError, match="429"):
            await embed_texts(["a"], api_key="sk-test", client=client)


async def test_embed_texts_empty_input_returns_empty() -> None:
    """No request should be made for an empty list."""
    vectors = await embed_texts([], api_key="sk-test")
    assert vectors == []


async def test_embed_query_returns_single_vector() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": [{"index": 0, "embedding": [0.5, 0.5, 0.5]}]},
        )

    async with _mock_transport(handler) as client:
        vec = await embed_query("hello", api_key="sk-test", client=client)
    assert vec == [0.5, 0.5, 0.5]
