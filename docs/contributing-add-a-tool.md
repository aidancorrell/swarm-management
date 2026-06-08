# Adding a new tool

How to expose a new capability to agents. Today the tool registry
ships `read_file`, `write_file`, `list_files`, `execute_shell`,
`code_search`, and `run_tests`. Adding a sixth typically takes 15–30
minutes of code + a couple of tests.

## What a tool is, mechanically

A class implementing the `Tool` protocol in
`packages/core/src/swarm_core/tools/base.py`:

```python
class Tool(Protocol):
    name: str
    description: str
    input_schema: dict[str, Any]   # Anthropic-compatible JSON Schema

    async def execute(self, params: dict[str, Any], context: ToolContext) -> str: ...
```

`name` is what the LLM uses to invoke the tool. `description` is
what it reads to decide *when* to invoke. `input_schema` constrains
what arguments the LLM can pass. `execute` runs the actual logic and
returns a string the LLM will see as a `tool_result`.

The `ToolContext` gives you the workspace path, the agent + task ids
(for logging), and the sandbox mode (`direct` vs `docker`).

## 1. Write the tool

Drop the file in `packages/core/src/swarm_core/tools/`. Use
`files.py` as your template for read-only behavior, `shell.py` for
anything that executes commands.

```python
# packages/core/src/swarm_core/tools/http_get.py
from __future__ import annotations

from typing import Any

import httpx

from .base import Tool, ToolContext


class HttpGet:
    """Fetch a URL via HTTP GET and return the body as a string."""

    name = "http_get"
    description = (
        "Fetch the body of a URL via HTTP GET. Useful for reading "
        "public documentation, openapi specs, or raw text files "
        "exposed on the web. The response body is truncated to 64 KB."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "Absolute URL beginning with http:// or https://",
            },
        },
        "required": ["url"],
    }

    async def execute(self, params: dict[str, Any], context: ToolContext) -> str:
        url = params["url"]
        if not (url.startswith("http://") or url.startswith("https://")):
            return f"ERROR: url must start with http(s)://, got {url!r}"
        async with httpx.AsyncClient(timeout=20.0) as client:
            try:
                resp = await client.get(url)
            except httpx.HTTPError as exc:
                return f"ERROR: HTTP error fetching {url}: {exc}"
        if resp.status_code >= 400:
            return f"ERROR: {resp.status_code} {resp.reason_phrase} for {url}"
        body = resp.text[:65536]
        truncated = " (truncated to 64 KB)" if len(resp.text) > 65536 else ""
        return f"{body}\n\n[fetched {url}{truncated}]"
```

## Style rules

- **Return strings, not exceptions, for *expected* failures.** Wrong
  URL, file not found, command exited non-zero — return a string
  starting with `ERROR:` so the agent can read it and try again.
  Raise only on programmer error (bad params past schema, internal
  invariant violation).
- **Truncate output.** Tool results land in the LLM's context window.
  A 5 MB log dump destroys the conversation. The shipped `read_file`
  / `execute_shell` cap at ~64 KB; match that.
- **Resolve paths through the workspace.** Any file-touching tool
  must reject paths that escape `context.workspace` (via `..`, absolute
  paths, or symlinks). See `_resolve_in_workspace` in `files.py`.
- **Sandbox shell-like tools.** If your tool runs subprocesses or
  hits the network, gate it behind `context.sandbox_mode`. See
  `shell.py:ExecuteShell` for the docker-vs-direct branch.
- **input_schema is the contract.** The LLM only sees the schema +
  description; it can't guess at undocumented fields. Be precise
  about types, required fields, and what each field means.

## 2. Register the tool

`packages/core/src/swarm_core/tools/registry.py:default_registry`
returns the registry used by the runtime. Add your tool there:

```python
def default_registry() -> ToolRegistry:
    r = ToolRegistry()
    r.register(ReadFile())
    r.register(WriteFile())
    r.register(ListFiles())
    r.register(ExecuteShell())
    r.register(RunTests())
    r.register(HttpGet())   # ← new
    return r
```

## 3. Expose it to agents

A tool exists in the registry, but an agent only gets it if its YAML
lists it under `tools:`:

```yaml
# packages/agents/community/my-agent/my-agent.yaml
tools:
  - read_file
  - write_file
  - http_get          # ← new
```

The runtime hands the agent only the tools its YAML names. This is
the access-control surface — you can ship a `delete_file` tool
without putting it on every agent's allowed list.

## 4. Tests

There's a per-tool test pattern in `packages/core/tests/`:

- `test_tools_files.py` — file tools
- `test_shell_tools.py` — shell tools (some are gated on the
  sandbox image being built)

For your new tool, write a `test_<name>_tool.py` covering:

- Happy path with valid params.
- Each schema-validated failure (bad URL prefix, wrong type).
- Truncation if your tool produces large output.
- Workspace escape rejection if your tool touches files.

Network-using tools should mock the HTTP layer (`respx` for `httpx`,
`responses` for `requests`). No real network calls in CI.

## 5. Docs

Add a short row to the tool reference in `docs/architecture.md`
(under "Tools available to agents"), with the tool name, description,
and the agents that have it by default. Update any builtin agent
YAMLs that should get the tool right away.

## Checklist

- [ ] `packages/core/src/swarm_core/tools/<name>.py`
- [ ] Registered in `default_registry()`
- [ ] Added to the `tools:` list of every agent that should have it
- [ ] Per-tool tests in `packages/core/tests/test_<name>_tool.py`
- [ ] Docs row in `docs/architecture.md`
- [ ] `uv run pytest packages/core/tests/ -q` passes
