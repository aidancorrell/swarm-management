# Open Source Autonomous Coding Platform — Project Plan v0.1

> **Handoff note:** Drop this file at the root of an empty repo and start a Claude Code session there. Work through Phase 0 in order. Don't skip the agent schema review gate.

## What we're building

A self-hostable, open-source alternative to Blitzy: a platform that orchestrates specialized AI agents to autonomously build software from a structured prompt. The target user is open-source developers and small teams running it locally with their own API keys.

### Differentiators

1. **Transparent agent roster.** Every agent has a visible "spidergraph" of abilities (languages, domains, task types). Users see who's on the team and what they're good at — like an RPG party screen. Auto mode picks the team; Manual mode lets power users assign agents to tasks.
1. **Web UI as the master surface.** Everything dial-able and monitored from one place. CLI comes later.
1. **OSS-native.** BYO API keys. Local model support via Ollama. No phone-home. Community-extensible agent definitions.
1. **Planning-forward.** Tech spec is editable and reviewed before code generation begins.

## Core principles

- **Async by default.** Long-running jobs, not chat. Stream progress to the UI.
- **Transparency first.** Every agent decision, model call, and validation step is inspectable.
- **Agent schema is the spine.** Everything routes through agent definitions. Get this right first.
- **Smallest vertical slice at each step.** End-to-end working beats feature-complete.

## Tech stack (locked)

|Layer          |Choice                                                     |Notes                                    |
|---------------|-----------------------------------------------------------|-----------------------------------------|
|Backend        |Python 3.12 + FastAPI + SQLAlchemy                         |Best LLM SDK ecosystem                   |
|Frontend       |Next.js 14 (App Router) + TypeScript + Tailwind + shadcn/ui|                                         |
|Spidergraph viz|react-force-graph                                          |Force-directed, interactive              |
|Job queue      |Celery + Redis                                             |Long-running, resumable                  |
|Database       |Postgres 16 + pgvector                                     |Single DB for everything incl. embeddings|
|Sandboxing     |Docker                                                     |Pluggable for Firecracker/E2B later      |
|LLM providers  |Anthropic (P0/P1) → OpenAI, Google, Ollama (P2)            |Behind a thin abstraction                |
|Code parsing   |tree-sitter (Phase 3)                                      |                                         |
|Package mgmt   |`uv` (Python), `pnpm` (TS)                                 |                                         |
|Dev env        |docker-compose                                             |                                         |

Ask before deviating.

## Monorepo structure

```
.
├── apps/
│   ├── web/                  # Next.js frontend
│   └── api/                  # FastAPI backend
├── packages/
│   ├── core/                 # Python: agent runtime, orchestration, providers
│   └── agents/               # Built-in agent definitions (YAML + prompts)
├── docs/
├── docker/                   # Sandbox runner image, etc.
├── docker-compose.yml
├── .env.example
├── README.md
└── PROJECT_PLAN.md           # this file
```

---

## THE AGENT DEFINITION SCHEMA (the spine)

This is the foundational data model. **Do not proceed past Phase 0 deliverable 6 until this is reviewed and locked.** Every phase downstream depends on it.

### Agent definition

Agents are plain YAML files. Anyone can author one.

```yaml
id: "backend-coder"            # stable identifier, kebab-case
name: "Backend Coder"
version: "0.1.0"
description: "Implements backend logic, API endpoints, data models"

# The spidergraph axes — what this agent can do
# Numeric (0-100) so the planner can match tasks to agents
abilities:
  languages:
    python: 95
    typescript: 80
    rust: 40
  domains:
    api_design: 90
    database: 85
    auth: 80
    ui: 10
  task_types:
    implementation: 95
    refactor: 75
    debugging: 70
    testing: 50
    documentation: 60

# Operating parameters
model:
  preferred: "claude-opus-4-7"
  provider: "anthropic"        # optional; inferred from model id when omitted
  fallback: ["claude-sonnet-4-6", "gpt-5"]
  temperature: 0.7             # optional; null = provider default

context_window_target: 100000
# Bound on self-correction rounds. One iteration = one model call (plus any
# tool calls in that turn). A failed output-schema check or reviewer
# rejection consumes one iteration and triggers a retry up to this limit.
max_iterations: 5
cost_tier: "premium"           # cheap | standard | premium | local

# Freeform discovery tags for the Phase 4 registry. Convention: lowercase
# kebab-case. Uniqueness is enforced; casing is not.
tags: ["backend", "python", "api"]

# Capability isolation
tools:
  - "read_file"
  - "write_file"
  - "run_tests"
  - "search_codebase"
  - "execute_shell"            # in sandbox only

# Prompts (resolved relative to this YAML file's directory)
system_prompt_path: "./prompts/backend-coder.system.md"
plan_prompt_path: "./prompts/backend-coder.plan.md"

# Output contract
output_schema: "code_changes"  # references a known output format
```

### Why this shape

- **`abilities`** powers the spidergraph and drives planner-side agent selection. Three axes (languages × domains × task_types) gives enough resolution without being unwieldy.
- **`model.preferred` + `fallback`** lets agents declare a default but allows user override (critical for OSS — users swap in local models). `provider` is optional; Phase 2 will use it for cross-provider routing.
- **`model.temperature`** lets each agent pin its own sampling temperature (`reviewer` wants ~0, `architect` wants more).
- **`tools`** enforces capability isolation. A docs agent shouldn't have shell access.
- **`cost_tier`** lets users filter for budget (key OSS concern). `local` covers Ollama/vLLM and signals "free but capability-bounded".
- **`tags`** are freeform and feed the Phase 4 registry's discovery UI; not load-bearing for the orchestrator.
- **YAML over code** so the community can publish agents without writing Python.

### Schema strictness

The loader is strict by design:

- `extra="forbid"` at every level — typos fail loudly at startup, not silently at runtime.
- `id` must match `^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$` (kebab-case, must start with a letter).
- Ability scores are integers in `[0, 100]`; floats and booleans are rejected.
- `tools` and `tags` must be unique.
- Prompt paths are resolved relative to the YAML file and must exist on disk.
- Duplicate `id`s across files raise at load time.

### Built-in agent roster (Phase 1)

|Agent           |Role                                         |
|----------------|---------------------------------------------|
|`architect`     |Generates tech spec from user prompt         |
|`planner`       |Decomposes spec into task DAG, assigns agents|
|`scaffolder`    |Creates project structure and dependencies   |
|`backend-coder` |Server-side logic, APIs, data models         |
|`frontend-coder`|UI implementation                            |
|`tester`        |Writes and runs tests                        |
|`reviewer`      |Critiques other agents' output before commit |

One YAML file per agent in `packages/agents/builtin/`.

---

## Phase 0 — Foundation ✅ COMPLETE

**Goal:** Working dev environment, one end-to-end LLM roundtrip from web UI.

### Deliverables (in order)

1. Monorepo scaffold with pnpm workspaces + uv workspace.
1. `docker-compose.yml` bringing up Postgres, Redis, api, web services.
1. FastAPI app with `/health` endpoint and structured logging.
1. Next.js app with a basic prompt input → response display, wired to the API.
1. Anthropic provider implementation in `packages/core/providers/anthropic.py`. Single function signature: `async def complete(messages, model, **kwargs) -> AsyncIterator[str]`. Streaming.
1. **Agent schema and loader.** Pydantic models for the schema above. Loader reads YAML files from `packages/agents/builtin/`, validates, surfaces clear errors on invalid definitions. **Review gate — lock the schema here before proceeding.**
1. One built-in agent: `architect` with a minimal system prompt that produces a tech spec from a user prompt.
1. Web UI: input prompt → call `/agents/architect/run` → stream response into a markdown viewer.
1. `.env.example` documenting `ANTHROPIC_API_KEY`, `DATABASE_URL`, `REDIS_URL`.
1. README with setup instructions (`git clone`, `cp .env.example .env`, `docker-compose up`, navigate to localhost).

### Acceptance criteria

- `docker-compose up` brings up the full stack with no manual steps beyond `.env`.
- User can type a prompt in the web UI, hit submit, see the architect agent's tech spec streaming back.
- Agent definitions in YAML are loaded and validated on API startup; invalid definitions log clear errors and prevent startup.
- All Phase 0 code has tests. CI runs them (GitHub Actions: pytest + vitest).

---

## Phase 1 — Greenfield vertical slice ✅ COMPLETE

**Goal:** Full happy path. Prompt → spec → plan → execute → repo back.

### Deliverables

1. Spec editor in web UI: markdown editor with live preview, save/approve action.
1. `planner` agent: takes approved spec, produces a task DAG with agent assignments. Output is structured JSON.
1. Agent Action Plan view in UI: visualize the DAG, show which agent handles which task, allow approval.
1. Docker sandbox runner: spins up ephemeral container per task, mounts workspace, runs agent with its declared tools.
1. Parallel task execution via Celery, respecting DAG dependencies.
1. Real-time progress streaming to the UI via WebSocket.
1. Remaining built-in agents: `scaffolder`, `backend-coder`, `frontend-coder`, `tester`, `reviewer`.
1. Validation step: run project's own tests in sandbox before completion.
1. Output: downloadable zip of the generated repo plus a `PROJECT_GUIDE.md` summarizing what was built.
1. Read-only spidergraph viz on the job page showing which agents got deployed for this job.

### Acceptance criteria

- A user can generate a small working Python CLI tool from a single prompt, end to end, with no manual intervention.
- Generated code passes the tests that the `tester` agent wrote.
- Job state survives an API restart mid-execution (Celery handles this for free if set up right).

---

## Phase 2 — Differentiators ✅ COMPLETE

**Goal:** The spidergraph becomes interactive. Multi-provider support. This is where it stops feeling like a clone.

### Deliverables

1. Interactive spidergraph: click to inspect agent abilities, see assigned tasks, enable/disable.
1. Auto mode vs Manual mode toggle on the Agent Action Plan screen.
1. Manual mode: user reassigns agents to tasks before execution; warnings when ability scores are low for a task.
1. Provider abstraction extended: OpenAI, Google Gemini, Ollama implementations behind the same interface.
1. Per-agent provider override in settings (e.g., use Ollama for `tester`, Anthropic for `architect`).
1. Job persistence (Postgres-backed) with full resume on crash.
1. Job history view with replay/inspect.
1. Cost estimation before kicking off a job (tokens × model price).

### Acceptance criteria

- A user can swap a local Ollama model in for one agent while keeping Anthropic for another, and a job runs successfully.
- A crashed job resumes from the last committed task on restart with no manual cleanup.

---

## Phase 3 — Existing codebases ✅ COMPLETE

**Goal:** Ingest a real repo and add features to it.

### Deliverables

1. Repo ingestion endpoint (path or GitHub URL).
1. Tree-sitter parser pipeline (Python, TS, Go, Rust to start).
1. Symbol/dependency graph stored in Postgres.
1. Code chunk embeddings in pgvector.
1. `code-search` tool: used by agents to query the knowledge graph.
1. New mode: "feature add" against existing codebase, using ingested context.
1. GitHub integration: read repo via OAuth, push branch + open PR.
1. `.projectignore` file support (gitignore syntax).

### Acceptance criteria

- A user can point at an OSS Python repo, ask for a new feature, and receive a PR that compiles and passes existing tests.

---

## Phase 4 — Community moat ✅ COMPLETE (P4.E VS Code extension deferred)

---

## Phase 5 — Demo → Usable ✅ COMPLETE

**Goal:** Close the gaps between "working demo" and "something you'd actually hand to a colleague."

### Deliverables

1. Fix registry install runtime crash (`.register()` → `.add()`).
2. `pr_url` field on `JobRun` — stored in DB, returned in API response, wired in both job endpoints.
3. Docker sandbox hardened: Node.js 20 + pnpm in image, `make sandbox` build target, skip-guarded tests.
4. API key auth middleware (`API_KEY` env var, off by default) + `SettingsPanel` in web UI.
5. Registry browser falls back to 7 builtin agents when remote URL unreachable.

### Acceptance criteria

- `POST /registry/install` no longer crashes — ✅
- Completed job with `open_pr=True` includes `pr_url` — ✅
- `make sandbox` documents the one-liner to enable docker mode — ✅
- `API_KEY=secret` returns 401 for requests without the key; `/health` always exempt — ✅
- Registry browser shows builtin agents even when registry URL 404s — ✅
- 182 tests passing, 2 skipped (docker tests — skip until `make sandbox` run) — ✅

**Goal:** Anyone can define and publish their own agents. This is the killer OSS feature.

### Deliverables

1. Agent SDK: documented schema, CLI validators, testing harness for agent authors.
1. Agent registry — start as a GitHub-based registry (agents are YAML + prompts, easy to host).
1. CLI to install/uninstall/list community agents.
1. Agent discovery and install flow in the web UI.
1. CLI tool with parity for power users.
1. VS Code extension (minimal — opens jobs in web UI from editor).

---

## Conventions

- **Style:** ruff (Python), prettier + eslint (TS). Pre-commit hooks.
- **Testing:** pytest (Python), vitest (TS). Required for every package. No phase ships without acceptance criteria passing.
- **Commits:** Conventional Commits.
- **Branches:** trunk-based, short-lived feature branches off `main`.
- **Secrets:** never in repo. `.env.example` always reflects required vars.
- **Docs:** every package has a README. Every public function has a docstring.
- **Logs:** structured JSON in API; human-readable in CLI.

## Open questions to resolve before Phase 2

1. **Project name.** Hold until Phase 1 ships. Avoid premature branding.
1. **License.** MIT recommended for max adoption; Apache 2.0 if patent grant matters.
1. **Hosted version later?** Affects auth design. Recommend skipping auth in P0/P1 (assume local self-host); revisit in P2.

## Notes for the Claude Code session

- Start at Phase 0, deliverable 1. Work in order.
- The agent schema (Phase 0, deliverable 6) is a **review gate**. Surface the proposed Pydantic models and YAML examples for human review before continuing.
- Prefer the smallest possible end-to-end slice at each step. Get something working before adding polish.
- All code is tested. Don't close out a phase until acceptance criteria pass.
- Ask before deviating from the locked tech stack.
- When in doubt, lean toward transparency: more logging, more inspection endpoints, more visible state in the UI.
