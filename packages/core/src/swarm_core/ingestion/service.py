"""Repo ingestion service — walks a directory, parses files, stores results.

This is the path real-world repos hit when they get connected to swarm.
A few things matter beyond "walk + parse":

- **Ignores must catch the chunky stuff.** node_modules and friends are
  obvious; less-obvious chunks like `target/` (Rust), `vendor/` (Go,
  PHP), `.terraform/`, JS coverage reports, and source-maps would
  otherwise blow the file budget on noise. The default list errs on
  the wider side; users can narrow back via a project `.projectignore`.

- **File-size cap is configurable.** Defaults to 512 KB which catches
  most generated code but is overrideable via `SWARM_MAX_FILE_SIZE`
  when someone has a legit large source file.

- **Skipped files are counted, not invisible.** Earlier versions of
  this service silently dropped files that were oversized, unreadable,
  or matched an ignore pattern. Now `IngestionResult.skipped_*` lets
  callers (API logs, UI) tell the user what they didn't get.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from .parser import parse_file

DEFAULT_IGNORE_PATTERNS = [
    # VCS
    ".git",
    ".svn",
    ".hg",
    # Python
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".venv",
    "venv",
    "env",
    ".env",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "*.egg-info",
    # Node / JS
    "node_modules",
    ".next",
    ".nuxt",
    ".turbo",
    ".parcel-cache",
    ".cache",
    "*.min.js",
    "*.min.css",
    "*.map",  # source maps are huge and useless to embed
    # Build artifacts
    "dist",
    "build",
    "out",
    "target",  # Rust / Java
    "vendor",  # Go / PHP / Ruby
    # Coverage + test artifacts
    "coverage",
    "htmlcov",
    ".nyc_output",
    # IaC / cloud
    ".terraform",
    "*.tfstate",
    "*.tfstate.backup",
    # Lockfiles (ignored by name OR extension — both forms appear)
    "*.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "uv.lock",
    "Cargo.lock",
    "Gemfile.lock",
    "poetry.lock",
    "composer.lock",
    # Binary / media
    "*.log",
    "*.jpg",
    "*.jpeg",
    "*.png",
    "*.gif",
    "*.ico",
    "*.svg",
    "*.webp",
    "*.avif",
    "*.pdf",
    "*.zip",
    "*.tar",
    "*.tar.gz",
    "*.tgz",
    "*.whl",
    "*.so",
    "*.dylib",
    "*.dll",
    "*.exe",
    "*.bin",
    "*.dat",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    # Editor / OS
    ".DS_Store",
    "Thumbs.db",
    ".idea",
    ".vscode",
]

# 512KB default; override via SWARM_MAX_FILE_SIZE (bytes).
_DEFAULT_MAX_FILE_SIZE = 512 * 1024


def _max_file_size() -> int:
    raw = os.environ.get("SWARM_MAX_FILE_SIZE")
    if not raw:
        return _DEFAULT_MAX_FILE_SIZE
    try:
        return max(1024, int(raw))
    except ValueError:
        return _DEFAULT_MAX_FILE_SIZE


# Kept as a module-level constant for tests / external callers that
# want to see the resolved value without re-reading env.
MAX_FILE_SIZE = _max_file_size()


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
    # Visibility into what we *didn't* ingest. The API logs this so
    # users can see at a glance whether their repo's interesting bits
    # were excluded by a default ignore.
    skipped_ignored: int = 0
    skipped_oversize: int = 0
    skipped_unreadable: int = 0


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
    max_size = _max_file_size()

    result = IngestionResult(repo_id=repo_id)

    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue
        rel = str(file_path.relative_to(root))

        if _should_skip(rel, default_spec, project_spec):
            result.skipped_ignored += 1
            continue

        try:
            size = file_path.stat().st_size
        except OSError:
            result.skipped_unreadable += 1
            continue

        if size > max_size:
            result.skipped_oversize += 1
            continue

        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            result.skipped_unreadable += 1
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
