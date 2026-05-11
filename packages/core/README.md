# swarm-core

Core runtime for the swarm management platform.

Owns:

- **`providers/`** — LLM provider abstractions. Phase 0 ships Anthropic only.
- **`agents/`** — the agent definition schema (Pydantic), the YAML loader, and
  the in-memory `AgentRegistry`. This is the spine of the platform; see
  `PROJECT_PLAN.md` for the schema contract.

## Tests

```bash
uv run pytest packages/core/tests
```
