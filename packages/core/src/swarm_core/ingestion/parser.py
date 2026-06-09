"""Source file parser using tree-sitter.

Extracts symbols (functions, classes, methods) and code chunks from
Python and TypeScript files. Other languages fall back to chunk-only mode.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LANG_EXTENSIONS = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
}

CHUNK_SIZE = 60  # lines per chunk (overlap handled at search time)


@dataclass
class ParsedSymbol:
    symbol_type: str  # function|class|method|import
    name: str
    qualified_name: str
    line_start: int  # 1-indexed
    line_end: int


@dataclass
class ParsedChunk:
    chunk_index: int
    content: str
    line_start: int
    line_end: int


@dataclass
class ParseResult:
    language: str
    symbols: list[ParsedSymbol] = field(default_factory=list)
    chunks: list[ParsedChunk] = field(default_factory=list)


def _try_import_ts_parser() -> Any | None:
    """Return a tree-sitter Parser for TypeScript, or None if unavailable."""
    try:
        import tree_sitter_typescript as tsts
        from tree_sitter import Language, Parser

        lang = Language(tsts.language_typescript())
        return Parser(lang)
    except Exception:
        return None


def _try_import_py_parser() -> Any | None:
    """Return a tree-sitter Parser for Python, or None if unavailable."""
    try:
        import tree_sitter_python as tspy
        from tree_sitter import Language, Parser

        lang = Language(tspy.language())
        return Parser(lang)
    except Exception:
        return None


def _extract_python_symbols(tree: Any, source_bytes: bytes) -> list[ParsedSymbol]:
    """Walk the tree-sitter AST and extract Python function/class nodes."""
    symbols: list[ParsedSymbol] = []

    def visit(node: Any, parent_class: str | None = None) -> None:
        if node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                class_name = source_bytes[
                    name_node.start_byte : name_node.end_byte
                ].decode()
                symbols.append(
                    ParsedSymbol(
                        symbol_type="class",
                        name=class_name,
                        qualified_name=class_name,
                        line_start=node.start_point[0] + 1,
                        line_end=node.end_point[0] + 1,
                    )
                )
                for child in node.children:
                    visit(child, parent_class=class_name)
        elif node.type in ("function_definition", "async_function_def"):
            name_node = node.child_by_field_name("name")
            if name_node:
                fn_name = source_bytes[
                    name_node.start_byte : name_node.end_byte
                ].decode()
                stype = "method" if parent_class else "function"
                qname = f"{parent_class}.{fn_name}" if parent_class else fn_name
                symbols.append(
                    ParsedSymbol(
                        symbol_type=stype,
                        name=fn_name,
                        qualified_name=qname,
                        line_start=node.start_point[0] + 1,
                        line_end=node.end_point[0] + 1,
                    )
                )
        else:
            for child in node.children:
                visit(child, parent_class=parent_class)

    visit(tree.root_node)
    return symbols


def _extract_ts_symbols(tree: Any, source_bytes: bytes) -> list[ParsedSymbol]:
    """Walk the tree-sitter AST and extract TypeScript function/class nodes."""
    symbols: list[ParsedSymbol] = []

    def visit(node: Any, parent_class: str | None = None) -> None:
        if node.type in ("class_declaration", "abstract_class_declaration"):
            name_node = node.child_by_field_name("name")
            if name_node:
                class_name = source_bytes[
                    name_node.start_byte : name_node.end_byte
                ].decode()
                symbols.append(
                    ParsedSymbol(
                        symbol_type="class",
                        name=class_name,
                        qualified_name=class_name,
                        line_start=node.start_point[0] + 1,
                        line_end=node.end_point[0] + 1,
                    )
                )
                for child in node.children:
                    visit(child, parent_class=class_name)
        elif node.type in (
            "function_declaration",
            "method_definition",
            "arrow_function",
        ):
            name_node = node.child_by_field_name("name")
            if name_node:
                fn_name = source_bytes[
                    name_node.start_byte : name_node.end_byte
                ].decode()
                stype = "method" if parent_class else "function"
                qname = f"{parent_class}.{fn_name}" if parent_class else fn_name
                symbols.append(
                    ParsedSymbol(
                        symbol_type=stype,
                        name=fn_name,
                        qualified_name=qname,
                        line_start=node.start_point[0] + 1,
                        line_end=node.end_point[0] + 1,
                    )
                )
        else:
            for child in node.children:
                visit(child, parent_class=parent_class)

    visit(tree.root_node)
    return symbols


def _chunk_lines(lines: list[str], chunk_size: int = CHUNK_SIZE) -> list[ParsedChunk]:
    chunks = []
    for i in range(0, len(lines), chunk_size):
        chunk_lines = lines[i : i + chunk_size]
        chunks.append(
            ParsedChunk(
                chunk_index=i // chunk_size,
                content="\n".join(chunk_lines),
                line_start=i + 1,
                line_end=i + len(chunk_lines),
            )
        )
    return chunks


_py_parser = None
_ts_parser = None


def parse_file(path: Path, content: str) -> ParseResult:
    """Parse a source file, returning symbols and chunks."""
    global _py_parser, _ts_parser

    ext = path.suffix.lower()
    language = LANG_EXTENSIONS.get(ext, "unknown")
    lines = content.splitlines()
    chunks = _chunk_lines(lines)
    symbols: list[ParsedSymbol] = []

    source_bytes = content.encode("utf-8", errors="replace")

    if language == "python":
        if _py_parser is None:
            _py_parser = _try_import_py_parser()
        if _py_parser is not None:
            try:
                tree = _py_parser.parse(source_bytes)
                symbols = _extract_python_symbols(tree, source_bytes)
            except Exception:
                pass  # fall through to chunk-only
    elif language == "typescript":
        if _ts_parser is None:
            _ts_parser = _try_import_ts_parser()
        if _ts_parser is not None:
            try:
                tree = _ts_parser.parse(source_bytes)
                symbols = _extract_ts_symbols(tree, source_bytes)
            except Exception:
                pass

    return ParseResult(language=language, symbols=symbols, chunks=chunks)
