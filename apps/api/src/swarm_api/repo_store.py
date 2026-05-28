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


async def search_chunks(
    repo_id: str,
    query: str,
    limit: int = 10,
) -> list[CodeChunkRecord]:
    """Keyword search over code chunk content."""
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


def clear_repo_store() -> None:
    """Test-only reset."""
    _repos.clear()
