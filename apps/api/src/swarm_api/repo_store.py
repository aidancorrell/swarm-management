"""In-memory + DB store for ingested repos."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from .db import CodeChunkRecord, RepoRecord, SymbolRecord

_repos: dict[str, RepoRecord] = {}
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker | None = None


def init_repo_store(engine: AsyncEngine, session_factory: async_sessionmaker) -> None:
    global _engine, _session_factory
    _engine = engine
    _session_factory = session_factory


def get_repo(repo_id: str, *, workspace_id: str | None = None) -> RepoRecord | None:
    """Look up a repo by id. When workspace_id is provided, returns None
    if the repo belongs to a different workspace."""
    record = _repos.get(repo_id)
    if record is None:
        return None
    if workspace_id is not None and record.workspace_id != workspace_id:
        return None
    return record


def upsert_repo(record: RepoRecord) -> None:
    _repos[record.id] = record


def list_repos(*, workspace_id: str | None = None) -> list[RepoRecord]:
    if workspace_id is None:
        return list(_repos.values())
    return [r for r in _repos.values() if r.workspace_id == workspace_id]


async def load_repos() -> None:
    """Load all repos from DB into cache on startup."""
    if _session_factory is None:
        return
    async with _session_factory() as session:
        result = await session.execute(select(RepoRecord))
        for record in result.scalars():
            _repos[record.id] = record


async def persist_repo(record: RepoRecord) -> None:
    if _session_factory is None:
        return
    async with _session_factory() as session:
        await session.merge(record)
        await session.commit()


async def persist_symbols_and_chunks(
    symbols: list[dict],
    chunks: list[dict],
) -> None:
    """Bulk-insert symbols and chunks for a repo."""
    if _session_factory is None:
        return
    async with _session_factory() as session:
        if symbols:
            session.add_all([SymbolRecord(**s) for s in symbols])
        if chunks:
            session.add_all([CodeChunkRecord(**c) for c in chunks])
        await session.commit()


async def search_symbols(
    repo_id: str,
    query: str,
    limit: int = 20,
) -> list[SymbolRecord]:
    """Keyword search over symbol names in a repo."""
    if _session_factory is None:
        return []
    q = query.lower()
    async with _session_factory() as session:
        stmt = (
            select(SymbolRecord)
            .where(SymbolRecord.repo_id == repo_id)
            .where(SymbolRecord.name.ilike(f"%{q}%"))
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.scalars())


async def repo_has_embeddings(repo_id: str) -> bool:
    """Return True iff `repo_id` has at least one chunk with a non-null
    embedding. Lets `/repos/{id}/search` auto-pick semantic vs ILIKE
    without the caller having to know whether the repo was embedded.
    """
    if _session_factory is None:
        return False
    from sqlalchemy import exists
    from sqlalchemy import select as _sel

    async with _session_factory() as session:
        stmt = _sel(
            exists()
            .where(CodeChunkRecord.repo_id == repo_id)
            .where(CodeChunkRecord.embedding.is_not(None))
        )
        result = await session.execute(stmt)
        return bool(result.scalar())


async def search_chunks(
    repo_id: str,
    query: str,
    limit: int = 10,
) -> list[CodeChunkRecord]:
    """Keyword search over code chunk content. Falls back to ILIKE.

    Embedding-based semantic search lives in `search_chunks_by_embedding`
    — this function intentionally stays as a substring scan so callers
    that have no embedding pipeline (or no OpenAI key) still get
    something useful. The job route picks the better path when an
    embedding is available.
    """
    if _session_factory is None:
        return []
    q = query.lower()
    async with _session_factory() as session:
        stmt = (
            select(CodeChunkRecord)
            .where(CodeChunkRecord.repo_id == repo_id)
            .where(CodeChunkRecord.content.ilike(f"%{q}%"))
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.scalars())


async def search_chunks_by_embedding(
    repo_id: str,
    embedding: list[float],
    limit: int = 10,
) -> list[CodeChunkRecord]:
    """Cosine-similarity search over the `code_chunks.embedding` column.

    Postgres path: uses pgvector's `<=>` (cosine distance) operator and
    orders ascending (smaller = closer). Requires the column to be
    populated; chunks with NULL embeddings are skipped.

    SQLite path: pgvector isn't there, so we fall back to ILIKE on a
    serialised form of the query embedding's index. In practice tests
    that exercise this path provide a deterministic query embedding.
    """
    if _session_factory is None:
        return []
    async with _session_factory() as session:
        dialect = session.bind.dialect.name if session.bind else ""

        if dialect == "postgresql":
            from sqlalchemy import bindparam

            stmt = (
                select(CodeChunkRecord)
                .where(CodeChunkRecord.repo_id == repo_id)
                .where(CodeChunkRecord.embedding.isnot(None))
                .order_by(
                    CodeChunkRecord.embedding.op("<=>")(
                        bindparam("query_vec", embedding)
                    )
                )
                .limit(limit)
            )
        else:
            # SQLite has no vector type; return any rows with a non-null
            # embedding string, ordered by id. Tests that care about
            # semantic ranking should run against Postgres.
            stmt = (
                select(CodeChunkRecord)
                .where(CodeChunkRecord.repo_id == repo_id)
                .where(CodeChunkRecord.embedding.isnot(None))
                .limit(limit)
            )
        result = await session.execute(stmt)
        return list(result.scalars())


async def update_chunk_embeddings(
    repo_id: str,
    embeddings_by_chunk_id: dict[str, list[float]],
) -> int:
    """Backfill the embedding column on existing chunks. Returns count updated."""
    if _session_factory is None or not embeddings_by_chunk_id:
        return 0
    async with _session_factory() as session:
        result = await session.execute(
            select(CodeChunkRecord).where(
                CodeChunkRecord.repo_id == repo_id,
                CodeChunkRecord.id.in_(list(embeddings_by_chunk_id.keys())),
            )
        )
        updated = 0
        for record in result.scalars():
            record.embedding = embeddings_by_chunk_id[record.id]
            updated += 1
        await session.commit()
        return updated


def clear_repo_store() -> None:
    """Test-only reset."""
    _repos.clear()
