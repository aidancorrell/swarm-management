"""Tests for the ingestion parser and service."""

from __future__ import annotations

from pathlib import Path

from swarm_core.ingestion.parser import parse_file
from swarm_core.ingestion.service import ingest_repo

# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------


def test_parse_python_file_extracts_functions_and_classes(tmp_path: Path) -> None:
    src = """\
class Foo:
    def bar(self):
        return 1

    def baz(self):
        return 2

def standalone():
    pass
"""
    p = tmp_path / "example.py"
    p.write_text(src)
    result = parse_file(p, src)

    assert result.language == "python"
    symbol_names = {s.name for s in result.symbols}
    symbol_types = {s.symbol_type for s in result.symbols}

    assert "Foo" in symbol_names
    assert "bar" in symbol_names
    assert "baz" in symbol_names
    assert "standalone" in symbol_names

    assert "class" in symbol_types
    assert "method" in symbol_types
    assert "function" in symbol_types

    # Verify qualified names are built correctly
    bar_sym = next(s for s in result.symbols if s.name == "bar")
    assert bar_sym.qualified_name == "Foo.bar"

    standalone_sym = next(s for s in result.symbols if s.name == "standalone")
    assert standalone_sym.qualified_name == "standalone"

    # Chunks should also be present
    assert len(result.chunks) >= 1


def test_parse_unknown_extension_returns_chunks_only(tmp_path: Path) -> None:
    src = "# This is Ruby code\ndef greet\n  puts 'hello'\nend\n"
    p = tmp_path / "script.rb"
    p.write_text(src)
    result = parse_file(p, src)

    assert result.language == "unknown"
    assert result.symbols == []
    assert len(result.chunks) >= 1


def test_ingest_repo_respects_projectignore(tmp_path: Path) -> None:
    # Create some regular Python files
    (tmp_path / "main.py").write_text("def main(): pass\n")
    (tmp_path / "helper.py").write_text("def helper(): pass\n")

    # Create log files that should be excluded by default
    (tmp_path / "app.log").write_text("some log content\n")
    (tmp_path / "debug.log").write_text("debug stuff\n")

    # Also create a file that .projectignore will exclude
    (tmp_path / "secret.txt").write_text("secret content\n")
    (tmp_path / ".projectignore").write_text("secret.txt\n")

    result = ingest_repo("test-repo", tmp_path)

    file_paths = {f.path for f in result.files}

    # Python files should be included
    assert "main.py" in file_paths
    assert "helper.py" in file_paths

    # Log files should be excluded by default ignore patterns
    assert "app.log" not in file_paths
    assert "debug.log" not in file_paths

    # secret.txt should be excluded by .projectignore
    assert "secret.txt" not in file_paths

    # .projectignore itself is not code — it's fine whether or not it appears
    # (it's not in the default ignore list, so it will be included as "unknown")


def test_chunk_splitting(tmp_path: Path) -> None:
    """A file with 150 lines should produce 3 chunks: 60/60/30."""
    lines = [f"line {i}" for i in range(1, 151)]
    content = "\n".join(lines)
    p = tmp_path / "bigfile.txt"
    p.write_text(content)

    result = parse_file(p, content)

    assert len(result.chunks) == 3

    c0, c1, c2 = result.chunks[0], result.chunks[1], result.chunks[2]

    assert c0.chunk_index == 0
    assert c0.line_start == 1
    assert c0.line_end == 60
    assert len(c0.content.splitlines()) == 60

    assert c1.chunk_index == 1
    assert c1.line_start == 61
    assert c1.line_end == 120
    assert len(c1.content.splitlines()) == 60

    assert c2.chunk_index == 2
    assert c2.line_start == 121
    assert c2.line_end == 150
    assert len(c2.content.splitlines()) == 30


def test_ingest_repo_returns_symbols_and_chunks(tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("def foo(): pass\nclass Bar: pass\n")
    result = ingest_repo("r1", tmp_path)

    assert len(result.files) >= 1
    assert any(f.path == "mod.py" for f in result.files)

    # All symbol dicts should have required keys
    for sym in result.symbols:
        assert "id" in sym
        assert "repo_id" in sym
        assert sym["repo_id"] == "r1"
        assert "name" in sym
        assert "symbol_type" in sym

    # All chunk dicts should have required keys
    for chunk in result.chunks:
        assert "id" in chunk
        assert "repo_id" in chunk
        assert "content" in chunk


def test_ingest_repo_default_ignores_skip_chunky_dirs(tmp_path: Path) -> None:
    """node_modules / target / vendor / .next etc. should never be parsed."""
    (tmp_path / "src.py").write_text("def keep(): pass\n")
    for chunky in ("node_modules", "target", "vendor", ".next", ".terraform"):
        d = tmp_path / chunky
        d.mkdir()
        (d / "noise.py").write_text("def skip_me(): pass\n")

    result = ingest_repo("r-ignores", tmp_path)

    paths = {f.path for f in result.files}
    assert paths == {"src.py"}, f"unexpected files ingested: {paths}"
    # Each chunky dir had one file → 5 skipped (the dirs themselves
    # aren't files so they don't increment the counter).
    assert result.skipped_ignored >= 5


def test_ingest_repo_default_ignores_skip_lockfiles_and_maps(tmp_path: Path) -> None:
    (tmp_path / "keep.py").write_text("x = 1\n")
    (tmp_path / "pnpm-lock.yaml").write_text("a: 1")
    (tmp_path / "bundle.js.map").write_text('{"version":3}')
    (tmp_path / "Cargo.lock").write_text('[[package]]\nname="foo"')

    result = ingest_repo("r-locks", tmp_path)

    paths = {f.path for f in result.files}
    assert paths == {"keep.py"}
    assert result.skipped_ignored == 3


def test_ingest_repo_reports_oversize_skips(tmp_path: Path, monkeypatch) -> None:
    """A file larger than SWARM_MAX_FILE_SIZE bumps skipped_oversize."""
    monkeypatch.setenv("SWARM_MAX_FILE_SIZE", "1024")  # 1 KB cap

    (tmp_path / "small.py").write_text("def a(): pass\n")
    # 2 KB of content, well above the 1 KB cap.
    (tmp_path / "huge.py").write_text("x = 1\n" * 400)

    result = ingest_repo("r-size", tmp_path)

    paths = {f.path for f in result.files}
    assert paths == {"small.py"}
    assert result.skipped_oversize == 1
    assert result.skipped_ignored == 0


def test_ingest_repo_oversize_cap_is_configurable(monkeypatch) -> None:
    """SWARM_MAX_FILE_SIZE is consulted on each call (not frozen at import)."""
    from swarm_core.ingestion.service import _max_file_size

    monkeypatch.setenv("SWARM_MAX_FILE_SIZE", "2048")
    assert _max_file_size() == 2048

    monkeypatch.delenv("SWARM_MAX_FILE_SIZE", raising=False)
    assert _max_file_size() == 512 * 1024  # default

    monkeypatch.setenv("SWARM_MAX_FILE_SIZE", "not-a-number")
    assert _max_file_size() == 512 * 1024  # falls back on parse error

    monkeypatch.setenv("SWARM_MAX_FILE_SIZE", "100")
    assert _max_file_size() == 1024  # floor of 1KB
