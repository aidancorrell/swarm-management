# swarm-core

Core runtime for the swarm management platform.

Owns:

- **`providers/`** — LLM provider abstractions. Phase 0 ships Anthropic only.
- **`agents/`** — the agent definition schema (Pydantic), the YAML loader, and
  the in-memory `AgentRegistry`. The spine of agent definitions; see
  `PROJECT_PLAN.md` for the schema contract.
- **`plans/`** — `TaskDag` + `TaskNode`: the planner agent's output format
  and the orchestrator's input. Validates structure (unique ids, resolvable
  deps, no cycles); `validate_against_registry` cross-checks assignments.

## Tests

```bash
uv run pytest packages/core/tests
```
