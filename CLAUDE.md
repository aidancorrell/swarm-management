# CLAUDE.md

Project-specific guidance for Claude Code working in this repo.
**If you're a fresh session: read the "Catch-up protocol" section first.**

## Catch-up protocol (read this when the user asks "where are we at")

To answer the user's "catch me up" prompt accurately, read in this order:

1. **`ROADMAP.md`** — the at-top "Session handoff" section is the
   single source of truth for current state. It lists the most recent
   commit hash, current test count, what shipped in the last batch,
   what's still stubbed, and where the user should verify first.
2. **`context.md`** (if present — gitignored, may not exist on a
   fresh clone) — per-session scratch notes from the immediately
   previous session.
3. **`git log --oneline -20`** — last 20 commits give you the recent
   work cadence and topic areas.
4. **This file (CLAUDE.md)** — current architecture + project
   conventions. Don't trust it for status; trust ROADMAP.

The answer to "where are we at" should:
- Quote the test count from ROADMAP's handoff section.
- Name the most-recent meaningful work (last 1-2 batches).
- Mention what's blocking the user vs. what's done.
- Surface stubs that need user action (the "Set these env vars" matrix
  and "Stubs that silently fail" list in ROADMAP).
- **NOT** invent status — if ROADMAP is unclear, ask.

## What this is

`swarm_management` (working title "swarm") is an OSS, self-hostable
autonomous coding platform. It orchestrates specialised agents
(architect → planner → scaffolder → implementers → tester → reviewer)
to build software from a prompt.

Two flavours of run, both first-class:

- **Greenfield** — no repo connected; the orchestrator scaffolds a
  new project from zero. User can specify a `target_dir` to control
  where files land. Powered by the CLI `swarm scaffold "…" --to <path>`
  and the web UI's GREENFIELD badge.
- **Existing local repo** — user points at an absolute path on disk;
  agents write changes into a scratch workspace and (optionally)
  open a PR via `GITHUB_TOKEN` PAT.

GitHub App integration exists (B1 — webhooks, installation tokens,
`@swarm` mention dispatch) but the user has **not registered the App
yet** as of 2026-05-29. Most product work currently targets the
greenfield + local-repo flow only.

## Source-of-truth files

| File | What it owns |
|---|---|
| `ROADMAP.md` | Current state + remaining work + every active follow-up. Read first. |
| `PROJECT_PLAN.md` | Original phase plan (historical). Useful for understanding why things are shaped the way they are. |
| `docs/quickstart.md` | Self-host setup walkthrough (5 min). |
| `docs/architecture.md` | How a prompt becomes code. Component-by-component tour. |
| `docs/cli.md` | `swarm` CLI command reference. |
| `docs/github-app-setup.md` | Step-by-step App registration. |
| `CLAUDE.md` (this file) | Architecture quirks + project conventions. **Not status.** |

## Status (last reviewed 2026-05-29)

Phases 0–5 of `PROJECT_PLAN.md` are complete. Phase A (foundations) is
fully done. Phase B (GitHub) is substantially in but gated on the
user registering the App. Phase C1 (real embeddings) is done. Some
of Phase D is done (Studio default, primitives, settings page,
landing); Phase E1 (compose hardening) is done. F (GTM) untouched.

For the exact list, read the at-top handoff section of `ROADMAP.md`.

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
  cli/      # swarm CLI (scaffold/agents/jobs/registry client)
docs/       # User-facing docs (quickstart, architecture, cli, github-app-setup)
docker/sandbox/   # Sandbox runner image (`make sandbox` to build)
ROADMAP.md       # Current state + remaining work
PROJECT_PLAN.md  # Original phase plan (historical)
```

Python is a `uv` workspace, JS/TS is a `pnpm` workspace.

## Common commands

```bash
# Python
uv sync --all-packages --all-extras
uv run pytest                              # full suite (~292 tests)
uv run pytest packages/core/tests/test_runtime.py -q   # one file
uv run ruff check .

# Frontend
pnpm install
pnpm --filter @swarm/web dev               # http://localhost:3000
pnpm --filter @swarm/web build

# API (solo mode, file-backed SQLite for quick dev)
DATABASE_URL="sqlite+aiosqlite:///$(pwd)/local-swarm.db" \
JOBS_DIR=/tmp/swarm-jobs-local \
  uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000

# CLI
uv run swarm scaffold "build a CLI for X" --to ~/projects/x
uv run swarm jobs list
uv run swarm jobs status <job_id>

# Docker
make sandbox        # build swarm-sandbox:latest (required for docker SANDBOX_MODE)
make up / make down # docker-compose stack
make migrate        # alembic upgrade head (Postgres only; SQLite uses create_all)
```

## Architectural notes (non-obvious)

### Routing + providers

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

### Orchestration

- **Task retry:** `Orchestrator.retry_task()` reruns the failed task plus
  any transitively SKIPPED/FAILED dependents. Optionally swaps agent and
  prepends the prior error to the prompt as a "Previous attempt failed"
  block (truncated to 1500 chars).
- **Agent invocation hook:** `Orchestrator(on_agent_invocation=…)` is
  a sync callback fired once per `AgentRuntime.run` call with the
  agent id. Used by the API to bump
  `swarm_agent_invocations_total{agent_id="…"}` in `/metrics`. swarm_core
  stays observability-agnostic.
- **Auto-pipeline:** `apps/api/src/swarm_api/auto_pipeline.py:run_full_pipeline`
  is the "from a prompt, do everything" path. Used by
  `POST /jobs/from-prompt` and the webhook `@swarm` mention handler.
  Runs architect → planner → orchestrator unattended.

### Persistence + concurrency

- **Job store (`apps/api/src/swarm_api/store.py`):** in-memory cache
  + **synchronous** Postgres writes (NOT fire-and-forget — that was the
  pre-Phase-A2 design). Each `JobEntry` has a private `asyncio.Lock`
  that serialises its push/finish against the DB; this fixes a UNIQUE
  race surfaced under concurrent persist.
- **Per-entry lock:** added in `fff10e6`. Don't remove without a
  replacement strategy (e.g. proper UPSERT via ON CONFLICT).
- **SSE events:** plain `list[str]` + `bool done` — survives the
  TestClient event loop quirks.
- **pgvector fallback:** `try: from pgvector.sqlalchemy import Vector;
  except ImportError: Text`. Works on hosts without pgvector installed.
- **Alembic on Postgres only:** SQLite uses `create_all`. Gated in
  `main.py:lifespan` and verified in CI's "migration smoke test" step.

### Auth + tenancy (Phase A1)

- **Solo mode** (default — `AUTH_SECRET` unset): every request resolves
  to a synthetic `solo-user` against the `solo-default` workspace.
  Self-host single-tenant.
- **Multi-tenant mode** (`AUTH_SECRET` set): Auth.js (next-auth v5)
  mints session JWTs in the Next.js layer; the FastAPI `auth.py`
  middleware verifies HS256 against the shared secret. Workspaces
  scoped via `X-Workspace-Id` header (falls back to user's first).
- **Legacy `ApiKeyMiddleware`** still exists for self-host CI / scripts
  (uses `X-API-Key` or `Authorization: Bearer`). No-op when `API_KEY=""`.
- **Per-workspace secrets** (Phase A3): `secrets_store.py` uses Fernet
  encryption with `SECRETS_MASTER_KEY` env. `/secrets` route returns
  503 when the key is unset.

### GitHub integration (Phase B — partial)

- **GitHub App primitives ship** in `github_app.py` and routes/`github.py`,
  but the user **has not registered the App** as of 2026-05-29. Until
  they do, `/github/app` returns `configured: false` and the legacy
  `GITHUB_TOKEN` PAT path is the only way to open a PR.
- **Webhook receiver** verifies HMAC and dispatches: installation
  lifecycle (mark suspended), `issue_comment` + `pull_request_review_comment`
  with `@swarm <prompt>` → auto-pipeline spawn → result posted back as
  comment.
- **PR flow:** `push_branch_and_open_pr` runs after a successful job
  when `open_pr=True` and `repo_id` is set. Resolves credentials via
  `_resolve_github_token` (App installation token preferred, PAT
  fallback). Supports `target_branch` and `draft` parameters.

### Greenfield first-class

- **`JobRunRequest.target_dir: str | None`** — absolute path the
  orchestrator writes into. None falls back to `$JOBS_DIR/<job_id>`.
- **Server-side validation** in `target_dir.py`: rejects sensitive
  system paths (`/etc`, `/usr`, etc.); optional `SWARM_TARGET_DIR_ROOTS`
  allowlist for multi-tenant.
- **Tildes expand** via `Path(...).expanduser().resolve()`.
- **CLI:** `swarm scaffold "<prompt>" --to <path>` posts to
  `/jobs/from-prompt` and polls until terminal. Exit 0/1/2 for
  completed/transport-error/failed.

### Repo ingestion (Phase C)

- **`ingest_repo`** walks the tree, parses with tree-sitter, chunks
  files. Default ignore list covers VCS, language build artifacts,
  lockfiles, source maps, IaC state, binaries, editor cruft.
- **Configurable size cap:** `SWARM_MAX_FILE_SIZE` (bytes, default
  512 KB, floor 1 KB).
- **Skipped-file counters** on `IngestionResult`:
  `skipped_ignored`, `skipped_oversize`, `skipped_unreadable`. Logged
  per ingest so users see what they didn't get.
- **Embeddings:** `embeddings.py` uses OpenAI `text-embedding-3-small`
  (1536 dims, matches the schema column). Opt-in at ingest via
  `embed=true` flag, or backfill via `POST /repos/{id}/embed`.
  Cosine search via pgvector's `<=>` operator; ILIKE fallback when
  no embeddings present.

### Observability + ops

- **`/health`** = liveness (cheap, no I/O); **`/ready`** = readiness
  (probes DB connectivity). Compose / k8s probes hit `/health`.
- **`/metrics`** — in-process Prometheus text format. Counters:
  `swarm_requests_total`, `swarm_requests_errors_total`,
  `swarm_jobs_started_total`, `_completed_total`, `_failed_total`,
  `_completed_duration_seconds_sum`, `_failed_duration_seconds_sum`,
  `swarm_agent_invocations_total{agent_id="…"}`.
- **`BodySizeLimitMiddleware`** rejects requests with
  `Content-Length > MAX_REQUEST_BODY_BYTES` (default 5 MiB). Webhook +
  health paths exempt.
- **`RequestIdMiddleware`** binds a `request_id` to structlog
  contextvars per request; echoes `X-Request-ID` on the response.
- **Sentry** is an opt-in extra (`sentry-sdk[fastapi]`); gated by
  `SENTRY_DSN`.
- **Workspace cleanup loop** in `workspace_cleanup.py` prunes
  `$JOBS_DIR/<job_id>` directories older than `JOBS_TTL_HOURS`
  (default 168 = 7 days). DB rows retained.

### Frontend

- **Routing:** `/` is the marketing landing, `/app` is the interactive
  app (the 642-line monolith), `/app/settings` is the dedicated
  settings page, `/app/jobs/[id]` is the per-job artifact page,
  `/app/jobs` is the index, `/sign-in` is the OAuth bounce.
- **Default theme is Studio** (not Arcade). 8 themes total — see
  `apps/web/lib/theme.ts`. Anti-FOUC inline script in `layout.tsx`
  reads `localStorage.swarm_theme` before paint.
- **Toast + Skeleton primitives** in `apps/web/components/`. Currently
  used by the settings page; rest of the app still uses inline
  errors and blinking-cursor placeholders. Migration is a noted
  follow-up.
- **WorkspaceSwitcher** in the top bar — chip in solo mode, dropdown
  in multi-tenant.
- **CSS vars don't resolve in SVG attributes** — use
  `style={{ fill: color, stroke: color }}` inline, not `fill={color}`.
- **Alpha:** use `color-mix(in srgb, var(--x) Npct, transparent)`,
  not hex-suffix concat like `${color}88`.
- **Auth.js v5** requires a `secret`. In dev/solo mode, `auth.ts`
  falls back to a stub secret so SessionProvider doesn't crash
  `/api/auth/session`. Prod must override via `AUTH_SECRET`.

### Pydantic / API contract

- **Pydantic v2 `extra="forbid"`:** the run schema rejects unknown
  fields. `current_action` lives on `TaskRun`, not `JobRun` — this
  caused a regression once; don't move it.
- **OpenAPI snapshot test** (`apps/api/tests/test_openapi_snapshot.py`)
  guards the contract. Intentional changes regenerate with
  `UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest …`.

## Tone / behavioural notes for this user

- **Pragmatic schema additions:** trusts a well-reasoned schema
  addition; skip marginal ones; report clearly. See feedback memory.
- **Greenfield is first-class:** don't frame the product around
  GitHub-only flows. The landing copy leads with both
  ("From prompt to PR, or prompt to project.").
- **GitHub App not yet registered** (as of 2026-05-29) — assume Phase B
  features are NOT live until the user says otherwise. Local-repo +
  greenfield flows are the active surface.
- **Remote-control mode:** the user sometimes runs Claude Code
  "remotely" (not at their computer). When this is in effect, prefer
  backend / docs / CLI / infra work over UI changes — they can't
  visually verify.
- **Don't hardcode the user's real email** in git commits — use git's
  configured identity. Never `-c user.email=…` overrides.
- **Phase 0 agent schema is locked** (since 2026-05-10); changes still
  need explicit sign-off.
- **Don't rename Python packages** (`swarm_core`, `swarm_api`) or the
  npm package (`@swarm/web`) — branding is on hold.
- **`claude-opus-4-7` rejects `temperature`** — omit it for any agent
  using opus-4-7.
- **Frontend `pnpm install` can be broken locally** — corepack on
  Node 23 ships a stale signing key. Use Node 20 or install pnpm
  standalone (`brew install pnpm`). CI is unaffected.
- **Architect/planner streaming:** when surfacing failures to the
  user, lead with what step failed ("planner failed") not the raw
  exception. The error messages in `auto_pipeline.py` already follow
  this pattern.

## Known stubs / things waiting on the user

These compile and render fine but don't work end-to-end until the user
fills them in. **Always check ROADMAP §"Follow-ups left by stubs" for
the canonical list.** Highlights:

- **GitHub OAuth App credentials** — `GITHUB_OAUTH_CLIENT_ID/SECRET`
  default to `"stub-…-replace-me"`; sign-in returns "Invalid client".
- **GitHub App** — `GITHUB_APP_ID/PRIVATE_KEY/NAME` unset; webhook
  dispatch and install-token PR flow don't activate.
- **`AUTH_SECRET`** — unset means solo mode; multi-tenant requires
  this + `openssl rand -base64 48`.
- **`SECRETS_MASTER_KEY`** — unset means `/secrets` route 503s.
- **WorkspaceSwitcher** + new settings page coexist with the old
  `SettingsPanel` gear dropdown. Remove the dropdown once the new
  surface is stable.
- **Auto-pipeline** persists spec/plan via `JobRecord.spec` /
  `plan_json` and exposes them at `/jobs/<id>/spec` and `/plan`. The
  artifact page UI doesn't have Spec/Plan tabs yet — UI follow-up.

## What's deferred for visual UI verification

These are intentionally on hold until the user can visually verify.
Don't start them blind during remote-control mode:

- D3 migration — adopt toast/skeleton primitives at existing call
  sites (PromptForm, JobView, RegistryBrowser, SpecEditor, PlanView).
- D4-pt2 — sweep absolute-px font sizes (`0.65em`, `font-size: 8px`)
  in older components.
- Spec/Plan/Execution tabs on `/app/jobs/[id]` — backend already
  ready, UI lift only.
- `/docs` route in Next that renders the `docs/*.md` files.
- Mobile-first layout audit (`AgentRoster` overflow, etc.).

## How to make a non-trivial change

1. Run the relevant tests first to confirm green baseline:
   `uv run pytest -q`
2. Make the change. Prefer editing existing files to creating new
   ones (per repo conventions).
3. Run tests + ruff. Both must pass: `uv run pytest -q && uv run ruff check .`
4. If the change touches the API surface, regenerate the OpenAPI
   snapshot intentionally:
   `UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest apps/api/tests/test_openapi_snapshot.py`
5. Update `ROADMAP.md` if the change closes a follow-up or adds a new
   stub. The user reads ROADMAP for orientation.
6. Commit with a real-content message (conventional commits format:
   `feat(scope): …`). Body should explain *why* and link relevant
   follow-up IDs (e.g. "Closes D6-followup-1").

## Possible next work (not committed to)

Read the "Cut lines and risks" + each `*-followup` section in
ROADMAP.md for the authoritative list. Highlights:

- **D3 migration** — adopt toast/skeleton primitives at the older
  call sites (mechanical, low risk, visible UX win).
- **Frontend Auth.js polish** — route gating middleware, hero
  screenshot on landing, real logo, /docs route.
- **B4-spawn-followup-2 UI** — Spec/Plan/Execution tabs on the job
  artifact page (backend endpoints exist).
- **Helm / Render / Fly templates** (E2) for hosted multi-tenant
  deployment.
- **Per-installation rate limit** (B4-spawn-followup-3) before
  webhooks go public.
- **Pricing + billing** (F1, F2) when the product story is sharper.
- **VS Code extension** (P4.E, deferred — lowest priority).
- **Populate community registry repo** (`aidancorrell/swarm-agent-registry`
  needs an `index.json`).
