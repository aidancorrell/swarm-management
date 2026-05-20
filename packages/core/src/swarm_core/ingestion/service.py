"""Repo ingestion service — walks a directory, parses files, stores results."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from .parser import parse_file

DEFAULT_IGNORE_PATTERNS = [
    ".git",
    ".svn",
    "__pycache__",
    "*.pyc",
    "node_modules",
    ".venv",
    "venv",
    "env",
    ".env",
    "dist",
    "build",
    ".next",
    ".turbo",
    "*.min.js",
    "*.min.css",
    "*.lock",
    "*.log",
    "*.jpg",
    "*.jpeg",
    "*.png",
    "*.gif",
    "*.ico",
    "*.svg",
    "*.pdf",
    "*.zip",
    "*.tar.gz",
    "*.whl",
]

MAX_FILE_SIZE = 512 * 1024  # 512 KB — skip huge files


@dataclass
class IngestedFile:
    path: str  # relative to repo root
    language: str
    symbol_count: int
    chunk_count: int


@dataclass
class IngestionResult:
    repo_id: str
    files: list[IngestedFile] = field(default_factory=list)
    symbols: list[dict] = field(default_factory=list)  # ready to insert
    chunks: list[dict] = field(default_factory=list)  # ready to insert


def _load_projectignore(root: Path) -> pathspec.PathSpec | None:
    ignore_file = root / ".projectignore"
    if not ignore_file.exists():
        return None
    patterns = ignore_file.read_text().splitlines()
    return pathspec.PathSpec.from_lines("gitignore", patterns)


def _should_skip(
    rel_path: str,
    default_spec: pathspec.PathSpec,
    project_spec: pathspec.PathSpec | None,
) -> bool:
    return default_spec.match_file(rel_path) or bool(
        project_spec and project_spec.match_file(rel_path)
    )


def ingest_repo(repo_id: str, root: Path) -> IngestionResult:
    """Synchronous ingestion — call from a background task or thread."""
    default_spec = pathspec.PathSpec.from_lines("gitignore", DEFAULT_IGNORE_PATTERNS)
    project_spec = _load_projectignore(root)

    result = IngestionResult(repo_id=repo_id)

    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue
        rel = str(file_path.relative_to(root))

        if _should_skip(rel, default_spec, project_spec):
            continue

        if file_path.stat().st_size > MAX_FILE_SIZE:
            continue

        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        parsed = parse_file(file_path, content)

        for sym in parsed.symbols:
            result.symbols.append(
                {
                    "id": secrets.token_hex(16),
                    "repo_id": repo_id,
                    "file_path": rel,
                    "language": parsed.language,
                    "symbol_type": sym.symbol_type,
                    "name": sym.name,
                    "qualified_name": sym.qualified_name,
                    "line_start": sym.line_start,
                    "line_end": sym.line_end,
                }
            )

        for chunk in parsed.chunks:
            result.chunks.append(
                {
                    "id": secrets.token_hex(16),
                    "repo_id": repo_id,
                    "file_path": rel,
                    "language": parsed.language,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "line_start": chunk.line_start,
                    "line_end": chunk.line_end,
                }
            )

        result.files.append(
            IngestedFile(
                path=rel,
                language=parsed.language,
                symbol_count=len(parsed.symbols),
                chunk_count=len(parsed.chunks),
            )
        )

    return result
