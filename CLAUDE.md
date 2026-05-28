# CLAUDE.md

Project-specific guidance for Claude Code working in this repo.

## What this is

`swarm_management` (working title "swarm") is an OSS, self-hostable
autonomous coding platform — positioned as a Blitzy alternative. It
orchestrates specialized agents (architect → planner → scaffolder →
implementers → tester → reviewer) to build software from a prompt.

**Canonical design doc:** `PROJECT_PLAN.md` at repo root owns schema,
phases, deliverables, and the locked tech stack. Read it before
non-trivial work.

## Status (as of 2026-05-28)

All phases 0–5 complete. **185 tests pass** (2 skipped — docker sandbox
tests skip until `make sandbox` is run). `ruff` clean.

7 built-in agents in `packages/agents/builtin/`: architect, planner,
scaffolder, backend-coder, frontend-coder, tester, reviewer.

Providers wired: Anthropic, OpenAI, Google Gemini, Ollama (via
`ProviderRegistry`).

## Repo layout

```
apps/
  api/      # FastAPI backend (swarm_api)
  web/      # Next.js 14 App Router (@swarm/web)
packages/
  core/     # swarm_core: runtime, orchestrator, providers, tools, ingestion
  agents/   # YAML agent definitions (builtin/ + community/)
  sdk/      # swarm-agent CLI (author/validate community agents)
  cli/      # swarm CLI (job/registry client)
docker/sandbox/   # Sandbox runner image (`make sandbox` to build)
PROJECT_PLAN.md   # source of truth
```

Python is a `uv` workspace, JS/TS is a `pnpm` workspace.

## Common commands

```bash
# Python
uv sync --extra dev
uv run pytest                              # full suite
uv run pytest packages/core/tests/test_runtime.py -q   # one file
uv run ruff check .

# Frontend
pnpm install
pnpm --filter @swarm/web dev               # http://localhost:3000
pnpm --filter @swarm/web build

# API
uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000

# Docker
make sandbox        # build swarm-sandbox:latest (required for docker SANDBOX_MODE)
make up / make down # docker-compose stack

# DB migrations (Postgres only — SQLite uses create_all)
make migrate                                  # alembic upgrade head
make migrate-revision name="add users table"  # autogenerate revision
```

## Architectural notes (non-obvious)

- **Provider routing:** `AgentRuntime` accepts `ChatClient | ProviderRegistry`
  and dispatches per `agent.model.provider`. `_get_chat_client` honors a
  per-task `provider_override`.
- **Per-agent model override:** `Orchestrator.run()` and `retry_task()` accept
  `agent_model_overrides: dict[str, str]` keyed by agent id; threaded through
  to `AgentRuntime.run(model_override=…)`.
- **Smart retry (rate limits / 5xx):** `_create_with_retry` in
  `agent_runtime.py` wraps every `chat_client.create` call. Detects 429,
  5xx, and SDK exception names (RateLimitError, APIConnectionError,
  APITimeoutError, …). Honors `retry-after` header; falls back to
  exponential jitter (max 6 retries, capped at 60s). Status piped to UI
  via `on_status_message → TaskRun.current_action`.
- **Task retry:** `Orchestrator.retry_task()` reruns the failed task plus
  any transitively SKIPPED/FAILED dependents. Optionally swaps agent and
  prepends the prior error to the prompt as a "Previous attempt failed"
  block (truncated to 1500 chars).
- **Job store:** in-memory (`store.py`) with Postgres write-through
  (`_persist` is fire-and-forget). Lifespan cleanup drains `_bg_tasks`
  with a 2s timeout before `engine.dispose()` to avoid hangs.
- **SSE events:** plain `list[str]` + `bool done` — survives the
  TestClient event loop quirks.
- **CodeSearchTool:** not in `default_registry`; injected at job creation
  when `repo_id` is set.
- **pgvector fallback:** `try: from pgvector.sqlalchemy import Vector;
  except ImportError: Text`. Works on hosts without pgvector installed.
- **Auth:** `ApiKeyMiddleware` is a no-op when `API_KEY=""` (the default).
  Set `API_KEY=…` to require `X-API-Key` or `Authorization: Bearer`.
  Frontend reads from `localStorage.swarm_api_key`.
- **Registry fallback:** `GET /registry` returns the 7 builtin agents
  (`installed: true`) when the remote fetch fails or is empty.
- **Sandbox:** `SANDBOX_MODE=path` (default — workspace-rooted tempdir,
  no container) or `SANDBOX_MODE=docker` (requires `make sandbox`).
  Docker mode is `--network none`.
- **PR flow:** `push_branch_and_open_pr` runs after a successful job
  when `open_pr=True` and `repo_id` is set; URL stored on
  `JobRun.pr_url`.
- **Pydantic v2 `extra="forbid"`:** the run schema rejects unknown
  fields. `current_action` lives on `TaskRun`, not `JobRun` — this
  caused a regression once; don't move it.

## Frontend conventions

- **Theming:** 8 themes (arcade default, studio, washi, terminal, tokyo,
  winter, beach, forest) driven by CSS variables in
  `apps/web/app/globals.css` under `[data-theme="…"]` blocks. Anti-FOUC
  inline script in `apps/web/app/layout.tsx` reads
  `localStorage.swarm_theme` before paint. Add/edit themes by adding a
  variable block — components consume `var(--bg-deep)`,
  `var(--agent-<id>)`, etc. Don't hardcode hex colors in components.
- **Agent colors:** `agentColor(id)` / `agentColorMix(id, pct)` from
  `apps/web/lib/agent-colors.ts`. **CSS vars don't resolve in SVG
  attributes** — use `style={{ fill: color, stroke: color }}` inline, not
  `fill={color}`.
- **Alpha:** use `color-mix(in srgb, var(--x) Npct, transparent)`, not
  hex-suffix concat like `${color}88` (breaks with CSS var strings).
- **Sprite filters:** per-theme grayscale/sepia/hue-rotate via
  `.agent-sprite` selectors in each theme block.
- **Layout:** scroll-snap proximity sections (`section[data-snap]`) +
  sticky `StepperRail` (lg+ only). Stages are always visible with
  locked-placeholder UI when not yet unlocked.

## Tone / behavioral notes for this user

- The user trusts pragmatic schema/feature additions — pick the
  genuinely critical adds, skip marginal ones, report clearly. See
  feedback memory.
- Don't hardcode the user's real email in git commits — use git's
  configured identity. Never `-c user.email=…` overrides.
- Phase 0 agent schema is locked (since 2026-05-10); changes still need
  explicit sign-off.
- Don't rename Python packages (`swarm_core`, `swarm_api`) or the npm
  package (`@swarm/web`) — branding is on hold.
- `claude-opus-4-7` rejects the `temperature` parameter — omit it for
  any agent using opus-4-7.

## Possible next work (not committed to)

- VS Code extension (P4.E, deferred — lowest priority)
- Real embedding search (replace ILIKE with pgvector cosine similarity)
- Hosted / multi-user auth
- Branding / final project name
- (Done 2026-05-28) Alembic wired for Postgres; SQLite still uses
  `create_all` (apps/api/alembic/, gated in `main.py:lifespan`)
- Populate community registry repo (`aidancorrell/swarm-agent-registry`
  needs an `index.json`)
