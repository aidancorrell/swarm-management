# Architecture overview

How a prompt becomes code. Aimed at someone who's run a job and wants
to know what happened.

## The 30-second mental model

```
prompt
  │
  ▼
┌───────────┐   spec markdown   ┌─────────┐   task DAG JSON   ┌──────────────┐
│ architect │ ────────────────▶ │ planner │ ────────────────▶ │ orchestrator │
└───────────┘                   └─────────┘                   └──────┬───────┘
                                                                     │ executes the DAG
                                                                     │ in topological waves
                                                                     ▼
                                                              ┌──────────────┐
                                                              │ scaffolder   │
                                                              │ backend-coder│
                                                              │ frontend-…   │
                                                              │ tester       │
                                                              │ reviewer     │
                                                              └──────┬───────┘
                                                                     │ each agent gets
                                                                     │ a sandboxed workspace
                                                                     ▼
                                                              writes to disk →
                                                              PR / download / Finder
```

Every box is an agent. Every arrow is a swarm-internal message + a
state transition on the JobRun.

## Components

### The agent registry

`packages/agents/builtin/` holds 7 first-party YAML agent definitions.
The community registry (configurable via `REGISTRY_URL`) hosts more.
At startup, `AgentRegistry` loads every YAML it finds and exposes them
to the rest of the system.

Each agent declares:

- `id`, `name`, `description`, `tags`
- `model.preferred` + optional `model.fallback` list
- `model.provider` (anthropic / openai / google / ollama)
- `system_prompt_path` (relative .md file)
- `abilities` (skill scores used for visualisations + auto-assignment)
- `cost_tier` (cheap / standard / premium / local)

Adding a new agent is a YAML file plus a markdown prompt. The
`swarm-agent` SDK (in `packages/sdk/`) lints + publishes them.

### The orchestrator

`packages/core/src/swarm_core/orchestrator/orchestrator.py`. Takes a
validated `Plan` (DAG of `TaskNode`) and runs it in topological waves:
all tasks whose deps are done fire in parallel; the next wave waits.

State for each task lives in `JobRun.tasks[id]: TaskRun`. The
orchestrator pushes a fresh `JobRun` snapshot to the SSE stream on
every transition (pending → running → completed/failed/skipped). The
`current_action` field on TaskRun gets updated as tools fire, giving
the UI a live "what is this agent doing right now" string.

Retry semantics live on the same object. `Orchestrator.retry_task()`
flips the failed task plus its transitively-skipped dependents back to
PENDING and reruns them. With `include_error=True`, the prior error +
output get prepended to the prompt so the agent can fix what it
broke.

### The runtime

`packages/core/src/swarm_core/runtime/agent_runtime.py`. Handles a
single agent execution:

- Tool-call loop (read_file, write_file, run_shell, code_search, etc.)
- Provider routing (Anthropic / OpenAI / Gemini / Ollama via
  `ProviderRegistry`)
- Smart retry on transient errors (429, 5xx, RateLimitError,
  APIConnectionError, APITimeoutError) with jittered exponential
  backoff capped at 60s, honoring `retry-after` headers
- Streaming output → orchestrator's `on_event` → SSE → UI

### The sandbox

Two modes:

- **path** (default) — workspace is a tempdir on the host. Tool calls
  run in-process with `cwd` set to that tempdir. Fast, no
  containerisation overhead. Good for trusted local dev.
- **docker** — every tool call spawns a `swarm-sandbox` container with
  `--network none` and the workspace bind-mounted. Build it once with
  `make sandbox`. Slower but isolated; the right choice for
  multi-tenant or untrusted-prompt scenarios.

Set via `SANDBOX_MODE` env. The orchestrator passes this through to
`AgentRuntime` which constructs the appropriate tool registry.

### The job store

`apps/api/src/swarm_api/store.py`. Hybrid:

- **In-memory cache** for live SSE events (transient by design — those
  are streamed once, not persisted).
- **Postgres** (or SQLite for tests / quick-start) as source of truth.
  Every `entry.push()` / `entry.finish()` does a synchronous write
  before returning, so a successful return means durable. No more
  fire-and-forget — previously a failed persist could lose the
  terminal state on restart.

### Multi-tenancy

Schema is in `apps/api/src/swarm_api/db.py`:

- `users` → `memberships` → `orgs` → `workspaces`
- Every `JobRecord` / `RepoRecord` / `SecretRecord` /
  `GitHubInstallationRecord` is scoped by `workspace_id`
- In solo mode (`AUTH_SECRET` unset), the synthetic `solo-default`
  workspace owns everything

The `AuthContext` dependency resolves at request time: solo if no
AUTH_SECRET, JWT-verified otherwise. Workspace selected via
`X-Workspace-Id` header (falls back to user's first workspace).

### The auto-pipeline

`apps/api/src/swarm_api/auto_pipeline.py`. The "from a prompt, do
everything" path. Used by:

- `POST /jobs/from-prompt` (the CLI and any non-step-by-step caller)
- The webhook `@swarm` mention handler (when the GitHub App is wired)

Runs architect → planner → orchestrator unattended, returns a JobRun
in terminal state. Each step that fails sets the JobRun to FAILED
with a human-readable error.

## What's intentionally NOT in this picture

- **The frontend's multi-step UI.** The architect/planner/execute
  page-state machine in `apps/web/app/app/page.tsx` is a UX shell
  around the same backend endpoints. The CLI proves you can skip it
  entirely.

- **A central scheduler.** Jobs run in FastAPI background tasks. For
  horizontal scaling you'd need Celery or similar; today a single API
  replica is the design point.

- **Plan editing during execution.** Once a Plan is validated and the
  orchestrator starts running, the DAG is fixed. Retries operate on
  the existing plan; "rewrite the plan mid-run" isn't supported.

## Storage layout

```
$JOBS_DIR/<job_id>/            ← per-job workspace (greenfield + existing-repo scratch)
                               ← persisted by the swarm-jobs volume in compose
                               ← pruned by workspace_cleanup after JOBS_TTL_HOURS

postgres-data/                 ← Postgres volume in compose
                               ← jobs / repos / users / orgs / secrets / installations

redis-data/                    ← Redis volume in compose
                               ← used today only for future scheduling; not on the hot path
```
