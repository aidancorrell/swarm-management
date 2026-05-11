# swarm-core

Core runtime for the swarm management platform.

Owns:

- **`providers/`** — LLM provider abstractions. Phase 0 ships Anthropic only.
- **`agents/`** — the agent definition schema (Pydantic), the YAML loader, and
  the in-memory `AgentRegistry`. The spine of agent definitions; see
  `PROJECT_PLAN.md` for the schema contract.
- **`plans/`** — `TaskDag` + `TaskNode` (planner's output) plus the `Plan`
  wrapper (DAG + `PlanMeta`). Validates structure, cycles, deps;
  `validate_against_registry` cross-checks agent assignments.
- **`runs/`** — execution state: `TaskRun`, `JobRun`, status enums,
  `ToolCallRecord`. The orchestrator builds and returns these.
- **`tools/`** — `Tool` protocol + workspace-bounded file tools (read /
  write / list) + a `ToolRegistry` that emits Anthropic-format schemas.
- **`runtime/`** — `AgentRuntime`: the LLM ↔ tool-call loop for a single task.
- **`orchestrator/`** — synchronous DAG walker that builds a `JobRun`.

## Tests

```bash
uv run pytest packages/core/tests
```
