"""Repo ingestion routes.

  POST /repos          — register + start ingestion (local path or GitHub URL)
  GET  /repos          — list all repos
  GET  /repos/{id}     — get repo status + stats
  DELETE /repos/{id}   — remove repo from registry
"""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from swarm_core.ingestion.service import ingest_repo

from .. import repo_store as _repo_store
from ..auth import AuthContext, get_auth_context
from ..db import RepoRecord
from ..logging import get_logger

router = APIRouter(prefix="/repos", tags=["repos"])
log = get_logger(__name__)


class IngestRequest(BaseModel):
    path: str | None = None  # local filesystem path
    url: str | None = None  # GitHub HTTPS URL (requires gitpython)


class RepoOut(BaseModel):
    id: str
    name: str
    path: str
    url: str | None
    status: str
    error: str | None
    symbol_count: int
    chunk_count: int
    created_at: datetime
    updated_at: datetime


def _record_to_out(r: RepoRecord) -> RepoOut:
    return RepoOut(
        id=r.id,
        name=r.name,
        path=r.path,
        url=r.url,
        status=r.status,
        error=r.error,
        symbol_count=r.symbol_count,
        chunk_count=r.chunk_count,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


@router.post("", status_code=202)
async def ingest(
    req: IngestRequest,
    background_tasks: BackgroundTasks,
    ctx: AuthContext = Depends(get_auth_context),
) -> RepoOut:
    if not req.path and not req.url:
        raise HTTPException(400, "Provide path or url")

    repo_id = secrets.token_hex(8)
    now = datetime.now(UTC)

    if req.path:
        local_path = Path(req.path).resolve()
        if not local_path.is_dir():
            raise HTTPException(
                400, f"Path does not exist or is not a directory: {req.path}"
            )
        name = local_path.name
        url = None
    else:
        # GitHub URL — clone first (deferred to background task)
        try:
            import git  # noqa: F401  gitpython availability check
        except ImportError as exc:
            raise HTTPException(
                503, "gitpython not installed; cannot clone from URL"
            ) from exc
        assert req.url is not None
        name = req.url.rstrip("/").split("/")[-1].removesuffix(".git")
        clone_dir = Path("/tmp/swarm-repos") / repo_id
        clone_dir.mkdir(parents=True, exist_ok=True)
        local_path = clone_dir
        url = req.url

    record = RepoRecord(
        id=repo_id,
        workspace_id=ctx.workspace_id,
        name=name,
        path=str(local_path),
        url=url,
        status="pending",
        error=None,
        symbol_count=0,
        chunk_count=0,
        created_at=now,
        updated_at=now,
    )
    _repo_store.upsert_repo(record)
    await _repo_store.persist_repo(record)

    # Capture url in closure explicitly
    _url = req.url

    async def run_bg() -> None:
        rec = _repo_store.get_repo(repo_id)
        assert rec is not None
        rec.status = "ingesting"
        rec.updated_at = datetime.now(UTC)
        _repo_store.upsert_repo(rec)
        await _repo_store.persist_repo(rec)

        try:
            if _url:
                import git

                log.info("repo.clone.start", repo_id=repo_id, url=_url)
                git.Repo.clone_from(_url, str(local_path))
                log.info("repo.clone.done", repo_id=repo_id)

            log.info("repo.ingest.start", repo_id=repo_id, path=str(local_path))
            result = await asyncio.to_thread(ingest_repo, repo_id, local_path)
            log.info(
                "repo.ingest.parsed",
                repo_id=repo_id,
                files=len(result.files),
                symbols=len(result.symbols),
                chunks=len(result.chunks),
            )

            await _repo_store.persist_symbols_and_chunks(result.symbols, result.chunks)

            rec.status = "ready"
            rec.symbol_count = len(result.symbols)
            rec.chunk_count = len(result.chunks)
            rec.updated_at = datetime.now(UTC)
            _repo_store.upsert_repo(rec)
            await _repo_store.persist_repo(rec)
            log.info("repo.ingest.done", repo_id=repo_id)

        except Exception as exc:
            rec = _repo_store.get_repo(repo_id)
            if rec:
                rec.status = "failed"
                rec.error = f"{type(exc).__name__}: {exc}"
                rec.updated_at = datetime.now(UTC)
                _repo_store.upsert_repo(rec)
                await _repo_store.persist_repo(rec)
            log.error("repo.ingest.error", repo_id=repo_id, error=str(exc))

    background_tasks.add_task(run_bg)
    return _record_to_out(record)


@router.get("", response_model=list[RepoOut])
async def list_repos(
    ctx: AuthContext = Depends(get_auth_context),
) -> list[RepoOut]:
    return [
        _record_to_out(r)
        for r in _repo_store.list_repos(workspace_id=ctx.workspace_id)
    ]


@router.get("/{repo_id}", response_model=RepoOut)
async def get_repo(
    repo_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> RepoOut:
    record = _repo_store.get_repo(repo_id, workspace_id=ctx.workspace_id)
    if record is None:
        raise HTTPException(404, f"repo {repo_id!r} not found")
    return _record_to_out(record)


@router.delete("/{repo_id}", status_code=204)
async def delete_repo(
    repo_id: str,
    ctx: AuthContext = Depends(get_auth_context),
) -> None:
    record = _repo_store.get_repo(repo_id, workspace_id=ctx.workspace_id)
    if record is None:
        raise HTTPException(404, f"repo {repo_id!r} not found")
    _repo_store._repos.pop(repo_id, None)
    # TODO: clean up symbols + chunks from DB


class SearchOut(BaseModel):
    symbols: list[dict]
    chunks: list[dict]


@router.get("/{repo_id}/search", response_model=SearchOut)
async def search_repo(
    repo_id: str,
    q: str,
    kind: str = "both",
    limit: int = 10,
    ctx: AuthContext = Depends(get_auth_context),
) -> SearchOut:
    record = _repo_store.get_repo(repo_id, workspace_id=ctx.workspace_id)
    if record is None:
        raise HTTPException(404, f"repo {repo_id!r} not found")

    if kind not in ("symbols", "chunks", "both"):
        raise HTTPException(400, "kind must be 'symbols', 'chunks', or 'both'")

    symbols: list[dict] = []
    chunks: list[dict] = []

    if kind in ("symbols", "both"):
        sym_records = await _repo_store.search_symbols(repo_id, q, limit)
        symbols = [
            {
                "name": s.name,
                "qualified_name": s.qualified_name,
                "type": s.symbol_type,
                "file": s.file_path,
                "lines": f"{s.line_start}-{s.line_end}",
            }
            for s in sym_records
        ]

    if kind in ("chunks", "both"):
        chunk_records = await _repo_store.search_chunks(repo_id, q, limit)
        chunks = [
            {
                "file": c.file_path,
                "lines": f"{c.line_start}-{c.line_end}",
                "content": c.content[:500],
            }
            for c in chunk_records
        ]

    return SearchOut(symbols=symbols, chunks=chunks)
