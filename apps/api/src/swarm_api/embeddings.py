"""Embedding helpers — provider-agnostic, but defaults to OpenAI.

This module exists because `repo_store.search_chunks` was claiming to
be a vector search while actually running ILIKE. The schema has had a
1536-dim embedding column the whole time; this fills it.

Model defaults:
- `text-embedding-3-small` (1536 dims) — matches the existing column.
  Cheap ($0.02 / 1M tokens), fast, and on par with the older
  `ada-002` for code.

The OpenAI API key is resolved from the workspace's secrets store if
present, else falls back to `OPENAI_API_KEY` env. Self-host single
tenant works either way.

This module is intentionally not wired into ingestion by default —
embedding every chunk costs real money. Callers opt in by passing
`embed=True` to `ingest_repo` (Phase C2 will handle automation).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import async_sessionmaker

DEFAULT_EMBED_MODEL = "text-embedding-3-small"
DEFAULT_EMBED_DIMS = 1536
OPENAI_EMBEDDINGS_URL = "https://api.openai.com/v1/embeddings"
# OpenAI accepts up to 2048 inputs per call; we batch smaller because
# individual code chunks can be 4-8 KB each.
EMBED_BATCH_SIZE = 64


class EmbeddingError(RuntimeError):
    pass


async def resolve_openai_key(
    session_factory: async_sessionmaker,
    *,
    workspace_id: str,
    fallback_env_key: str,
    master_key: str,
) -> str | None:
    """Look up the OpenAI key for a workspace: secret store first, env fallback."""
    if master_key:
        from . import secrets_store

        try:
            stored = await secrets_store.decrypt_for_use(
                session_factory,
                workspace_id=workspace_id,
                name="openai_api_key",
                master_key=master_key,
            )
            if stored:
                return stored
        except Exception:
            pass
    return fallback_env_key or None


async def embed_texts(
    texts: list[str],
    *,
    api_key: str,
    model: str = DEFAULT_EMBED_MODEL,
    client: httpx.AsyncClient | None = None,
) -> list[list[float]]:
    """Embed a list of strings. Batches behind the scenes."""
    if not api_key:
        raise EmbeddingError("no OpenAI API key available")
    if not texts:
        return []

    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=60.0)
    try:
        out: list[list[float]] = []
        for i in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[i : i + EMBED_BATCH_SIZE]
            resp = await client.post(
                OPENAI_EMBEDDINGS_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={"model": model, "input": batch},
            )
            if resp.status_code != 200:
                raise EmbeddingError(
                    f"OpenAI embeddings returned {resp.status_code}: {resp.text}"
                )
            payload = resp.json()
            data = sorted(payload["data"], key=lambda d: d["index"])
            out.extend(d["embedding"] for d in data)
        return out
    finally:
        if owns_client:
            await client.aclose()


async def embed_query(
    text: str,
    *,
    api_key: str,
    model: str = DEFAULT_EMBED_MODEL,
    client: httpx.AsyncClient | None = None,
) -> list[float]:
    """Convenience: embed a single query string."""
    out = await embed_texts([text], api_key=api_key, model=model, client=client)
    return out[0]
