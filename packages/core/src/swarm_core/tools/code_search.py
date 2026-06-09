"""code_search tool — agents use this to look up symbols and code chunks."""

from __future__ import annotations

import json
from typing import Any


class CodeSearchTool:
    """Search the ingested codebase for symbols and code matching a query.

    Agents must be given a repo_id at runtime. The tool calls back to the
    API via HTTP (or to an injected search function in tests).
    """

    name = "code_search"
    description = (
        "Search the ingested codebase for functions, classes, or code snippets "
        "matching a query. Returns symbol names, file paths, and code chunks."
    )
    input_schema: dict[str, Any] = {  # noqa: RUF012 — JSON Schema, deliberately shared
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Symbol name, function name, or code concept to search for",
            },
            "kind": {
                "type": "string",
                "enum": ["symbols", "chunks", "both"],
                "description": "What to search: named symbols, raw code chunks, or both",
                "default": "both",
            },
            "limit": {
                "type": "integer",
                "description": "Max results to return (default 10)",
                "default": 10,
            },
        },
        "required": ["query"],
    }

    def __init__(
        self,
        search_fn: Any | None = None,
        repo_id: str | None = None,
    ) -> None:
        """
        search_fn: async callable(repo_id, query, kind, limit) -> dict
        repo_id: the ingested repo to search
        """
        self._search_fn = search_fn
        self._repo_id = repo_id

    async def __call__(
        self,
        *,
        query: str,
        kind: str = "both",
        limit: int = 10,
        **_: Any,
    ) -> str:
        if self._search_fn is None or self._repo_id is None:
            return json.dumps({"error": "code_search is not configured for this job"})
        try:
            result = await self._search_fn(
                repo_id=self._repo_id,
                query=query,
                kind=kind,
                limit=limit,
            )
            return json.dumps(result, indent=2)
        except Exception as exc:
            return json.dumps({"error": str(exc)})

    async def execute(self, params: dict[str, Any], context: Any) -> str:
        """Satisfy the Tool protocol so the runtime can call this tool."""
        return await self(
            query=params.get("query", ""),
            kind=params.get("kind", "both"),
            limit=params.get("limit", 10),
        )
