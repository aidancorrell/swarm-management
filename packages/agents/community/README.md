# Community agents

Specialist agent definitions contributed by the community. The
orchestrator can dispatch any of these the same way it dispatches the
built-ins in `packages/agents/builtin/` — the planner picks one based
on the abilities matrix and the task type.

## What lives here

| Agent | What it's for |
|---|---|
| [`rust-coder/`](./rust-coder/) | Idiomatic Rust — CLIs, services, library crates. |
| [`vue-coder/`](./vue-coder/) | Vue 3 + Composition API + Pinia. SPAs, dashboards, component libraries. |
| [`terraform-coder/`](./terraform-coder/) | HCL infrastructure — modules, environments, providers (AWS / GCP / Azure). |
| [`python-test-writer/`](./python-test-writer/) | Pytest specialist with disciplined mocking. |
| [`db-migration-reviewer/`](./db-migration-reviewer/) | Read-only review of Postgres / SQLite migrations for locking, downtime, and data-loss risks. |
| [`docs-writer/`](./docs-writer/) | README sections, CHANGELOG entries, prose docs. |
| [`data-analyst/`](./data-analyst/) | Stub — needs flesh. PRs welcome. |

These real examples make the registry concept tangible. The goal is
for someone landing in this directory to see what a real community
agent looks like, fork it, and submit their own.

## How an agent is structured

Each agent lives in its own directory:

```
community/<agent-name>/
  <agent-name>.yaml             # required — agent definition
  prompts/
    <agent-name>.system.md      # required — system prompt
```

The YAML schema is documented in
[`packages/core/src/swarm_core/agents/schema.py`](../../core/src/swarm_core/agents/schema.py).
Validate locally with the `swarm-agent` CLI from `packages/sdk/`:

```bash
uv run swarm-agent validate packages/agents/community/<your-agent>/<your-agent>.yaml
```

## Submitting an agent

1. Open a [community agent issue](https://github.com/aidancorrell/swarm-management/issues/new?template=agent_submission.yml)
   first to discuss the role.
2. Scaffold with `uv run swarm-agent new --name your-agent --community`
   (writes the YAML + prompts skeleton in the right place).
3. Edit. Be honest about the abilities scores — they directly affect
   when the planner reaches for your agent.
4. Validate (`swarm-agent validate`).
5. Open a PR. CONTRIBUTING.md covers the rest.

## Abilities matrix

Three dimensions: languages, domains, task types. Scores are 0–100.
Calibrate against the builtin agents in `packages/agents/builtin/`:
backend-coder rates `python: 95` and `ui: 10`. Match that scale —
a 95 is "this is the agent's bread and butter," a 50 is "competent
but not a specialist," a 10 is "actively avoid sending this kind of
work here."
