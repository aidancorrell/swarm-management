# ROADMAP

Path from late-stage MVP to viable, marketable product. Companion to
`PROJECT_PLAN.md` (which owns phases 0–5, already complete) — this doc
owns the post-MVP product roadmap.

## ⚠️ Session handoff (2026-05-29 — read first)

Single, focused punch list of what to check, configure, and verify
after the big push. The detailed "Follow-ups left by stubs" section
near the bottom of this doc is the authoritative catalogue; this is
the cheat sheet.

**Current branch:** `main` at `d711d2f` (pushed). **292 backend tests
pass**, ruff clean, OpenAPI surface snapshot committed. Frontend types
**not verified locally** — see "Known broken locally" below.

### What changed in the last remote-control batch

Backend solidity work — no UI changes, all testable headlessly:

- **Auto-pipeline end-to-end tests** — 7 tests exercise the full
  architect → planner → orchestrator chain with queued provider
  responses, catching the failure modes (empty architect, bad JSON,
  unknown agent) and the happy-path handoffs.
- **Webhook dispatch tests** — 7 tests for `@swarm` mention routing
  (which payloads dispatch, which don't, HMAC failures).
- **`/ready` endpoint** — separate from `/health`, probes the DB.
  Returns 503 with per-component status when something's sick.
- **Body-size limit middleware** — 5 MiB default cap on
  Content-Length to prevent OOM via massive payloads. Webhook path
  exempt.
- **Per-entry asyncio lock on store persistence** — fixes a latent
  race where concurrent push+finish could UNIQUE-collide on the
  jobs row. Surfaced while writing concurrency tests.
- **OpenAPI surface snapshot** — `apps/api/tests/snapshots/openapi_surface.json`
  catches accidental contract changes. Regenerate intentionally with
  `UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest …`.
- **More /metrics** — job duration sums + per-agent invocation
  counters. The agent counter is wired through a new
  `Orchestrator(on_agent_invocation=...)` hook so swarm_core stays
  observability-agnostic.
- **CLI commands** — `swarm jobs download <id>`, `swarm jobs spec <id>`,
  `swarm jobs plan <id>`, plus the earlier `swarm scaffold` —
  every job inspection task is now headless-doable.
- **Docs** — `docs/quickstart.md`, `docs/architecture.md`,
  `docs/cli.md`, and a refreshed README. Stale phase-status tables
  removed.
- **Greenfield first-class** — `target_dir` field on job requests
  (with server-side path-traversal validation), GREENFIELD badge in
  the plan view, prominent workspace-path display on `/app/jobs/<id>`
  with a Copy button.
- **Compose hardening** — healthchecks + restart policies on every
  service, Phase A-C env passthrough, dev-override template at
  `compose.override.yml.example`.

### Where I'd start verifying when you're back

1. **Smoke the CLI** — `uv run swarm scaffold "build a CLI fortune
   cookie program" --to ~/scratch/fortune`. If the architect +
   planner + orchestrator run end-to-end against real Anthropic and
   write files to `~/scratch/fortune/`, the entire backend stack is
   genuinely working.
2. **Verify the OpenAPI snapshot wasn't drifted by my changes** —
   `uv run pytest apps/api/tests/test_openapi_snapshot.py`. Should
   pass.
3. **Check `/ready` against a real Postgres** — `make up`, then
   `curl localhost:8000/ready`. Should return 200 with
   `components.database == "ok"`.
4. **Frontend changes from earlier batches** still need your eyes —
   the landing page, the `/app/settings` page, the WorkspaceSwitcher,
   the GREENFIELD badge, the artifact-page workspace path display.
   Those are unchanged in this batch but unverified visually.

### 1. Test this first (manual smoke tests, in this order)

These are the highest-risk surfaces I changed but couldn't end-to-end
verify myself. Hit them before doing anything else.

1. **Backend boots in solo mode** — default config, no extra env:
   ```
   uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000
   ```
   Then `curl localhost:8000/health` (200) and `curl localhost:8000/me`
   (should return solo user). If either 500s, the change to
   `app.state.session_factory` in the lifespan got stale somewhere.

2. **Frontend boots** — `pnpm --filter @swarm/web dev`, hit
   http://localhost:3000:
   - You should see the **new marketing landing page**, not the app.
     Big change vs. last week.
   - Click "Try it now" — lands at `/app`, which is the old monolith
     unchanged in behavior.
   - Top bar should show: workspace chip (solo), "⚙ SETTINGS" link,
     and the old gear dropdown (still there for theme/key quick access
     until the new settings page stabilises).
   - Click "⚙ SETTINGS" — `/app/settings` should render with
     Identity / Workspaces / GitHub / Secrets / Theme / Legacy key
     sections.
   - Default theme should be **Studio** (clean editorial), not Arcade.
     Old localStorage values still apply if you have one saved.

3. **Run a job end-to-end** — old flow, just verify nothing
   regressed under the new auth/workspace plumbing. Prompt → spec →
   plan → execute. Job state should survive an API restart (A2).

4. **Migrations** — `make migrate` against a fresh Postgres should
   apply 0001 → 0004 cleanly. CI runs this against SQLite each push;
   Postgres is on you.

### 2. Set these env vars to unlock features

Most of what I built is gated. The defaults give you solo-mode +
ILIKE search + no GitHub bot. Add env vars to turn things on.

| Env var | Unlocks | Setup notes |
|---|---|---|
| `AUTH_SECRET` (long random) | Multi-tenant mode, JWT auth, `/sign-in` | `openssl rand -base64 48`. Must match between Next.js and FastAPI processes. |
| `GITHUB_OAUTH_CLIENT_ID` / `_SECRET` | GitHub sign-in (Auth.js) | Register OAuth App: callback `<host>/api/auth/callback/github` |
| `GITHUB_APP_ID` / `_PRIVATE_KEY` / `_NAME` | Real GitHub PR-opening + `@swarm` mentions | Separate from OAuth App — see B1-followup-1 below. Permissions: contents/PR/issues/checks; events: issue_comment, pull_request, pull_request_review_comment, installation |
| `GITHUB_APP_WEBHOOK_SECRET` | `/github/webhook` accepts payloads | Set when you register the App (anything random) |
| `PUBLIC_ORIGIN` | Correct redirects from GitHub callbacks | e.g. `https://swarm.example.com`; use ngrok URL locally |
| `SECRETS_MASTER_KEY` (Fernet) | `/secrets` write endpoint | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `OPENAI_API_KEY` | Semantic search (cosine) over ingested repos | Or store per-workspace as secret name `openai_api_key` |
| `SENTRY_DSN` | Exception reporting | Optional. Requires installing the `sentry` extra. |

### 3. Known broken locally

- **`pnpm install` fails** — corepack on Node 23 ships a stale
  signing key. Either `npm i -g corepack@latest`, install pnpm
  standalone, or downgrade Node to 20. CI is unaffected (clean Node
  20 runner) so the workflow file will validate the frontend even
  if your laptop can't.
- **Frontend has not been typechecked since A1 step 3** — every
  React component I added (Toast, Skeleton, WorkspaceSwitcher,
  SettingsPage, LandingPage, sign-in page, SessionProviderWrapper)
  needs `pnpm typecheck` once you can install. Drift between my
  hand-written types and the real next-auth v5 signatures is the
  most likely issue.

### 4. Stubs that will silently fail until replaced

These are intentional placeholders. They compile + render fine but
break at runtime when you actually try to use them:

- `apps/web/auth.ts` — `GITHUB_OAUTH_CLIENT_ID` /
  `GITHUB_OAUTH_CLIENT_SECRET` default to `"stub-client-id-replace-me"`
  / `"stub-client-secret-replace-me"`. Sign-in will hit GitHub's
  "Invalid client" error until you register the OAuth App and set
  the real env vars.
- `apps/api/.../routes/github.py` — webhook dispatch for
  `pull_request_review_comment.created` spawns a fresh job instead
  of retrying a task on the original. Works, but expensive — see
  B4-spawn-followup-1.
- `apps/api/.../auto_pipeline.py` — failures from architect /
  planner / orchestrator are caught and surfaced as a FAILED
  JobRun, but the intermediate spec + plan aren't persisted as
  standalone artifacts. Refreshing the job page after the architect
  step loses that intermediate state. B4-spawn-followup-2.
- `apps/api/.../routes/repos.py` (POST /repos/{id}/embed) — runs
  synchronously; a repo with thousands of chunks blocks the request
  for minutes. Move to background task before exposing to anyone
  else.
- `apps/web/app/page.tsx` (landing) — placeholder `★ swarm`
  wordmark instead of a real logo; no hero screenshot; no /docs
  route; no auth-direction route gating to send authed users
  straight to /app. D2-followup.
- `apps/web/app/sign-in/page.tsx` — minimal one-button screen,
  Studio-themed but bare. Onboarding ("here's what swarm does")
  belongs here too.
- `apps/web/components/SettingsPanel.tsx` (the old gear dropdown)
  is **still rendered** next to the new `/app/settings` link. Kept
  intentionally for theme/key quick access during testing; remove
  once you're confident the new page covers everything you reach
  for. D5-followup.

### 5. Where to look in the codebase

| Concern | File |
|---|---|
| Auth context resolution | `apps/api/src/swarm_api/auth.py` |
| JWT minting (frontend → backend) | `apps/web/app/api/auth/swarm-token/route.ts` |
| User provisioning on first sign-in | `apps/api/src/swarm_api/routes/provision.py` |
| Workspace-scoped DB models | `apps/api/src/swarm_api/db.py` (SOLO_* constants) |
| Per-workspace encrypted secrets | `apps/api/src/swarm_api/secrets_store.py` |
| GitHub App credentials + caching | `apps/api/src/swarm_api/github_app.py` |
| Webhook receiver + dispatch | `apps/api/src/swarm_api/routes/github.py` |
| `@swarm` mention → job pipeline | `apps/api/src/swarm_api/auto_pipeline.py` |
| Embedding search (OpenAI) | `apps/api/src/swarm_api/embeddings.py` |
| Marketing landing | `apps/web/app/page.tsx` (NEW location of `/`) |
| The interactive app | `apps/web/app/app/page.tsx` (MOVED from `/`) |
| Toast / Skeleton primitives | `apps/web/components/{Toast,Skeleton}.tsx` |
| Settings page | `apps/web/app/app/settings/page.tsx` |

### 6. The detailed catalogue

Every numbered "X-followup" entry in the long section below is still
authoritative. The handoff above just surfaces the ones most likely
to bite you first.

---

## Honest assessment (2026-05-28)

**Verdict: A strong late-stage MVP. Not a viable product yet, but the
bones are real.** The orchestrator/agent runtime, multi-provider
routing, sandbox, retry logic, and DAG executor are genuinely solid.
185 tests pass and they're not vanity tests. But the surface area a
paying customer would touch — GitHub integration, auth, search,
onboarding, UI polish — is mostly demo-shaped.

### What's actually built well
- Orchestrator with wave-based DAG execution, retry-with-context,
  per-agent model overrides
- Multi-provider abstraction (Anthropic/OpenAI/Gemini/Ollama) with
  clean dispatch
- Smart retry/backoff for rate limits across providers
- Sandbox modes (path + docker `--network none`)
- 7 well-defined agent roles with locked schema
- Live SSE streaming of tool actions and status

### The five gaps that make this not-yet-a-product
1. **GitHub integration is one PAT-driven push script.**
   `apps/api/src/swarm_api/github.py` clones with a token-in-URL,
   commits, pushes, opens a PR against hardcoded `main`. No GitHub App,
   no OAuth, no webhooks, no PR review comments, no issue linking, no
   per-org credentials.
2. **Code search lies.** Schema declares pgvector embeddings;
   `repo_store.py` uses `ILIKE %q%`. It's grep with a database. No
   semantic retrieval, no incremental sync, hard 512KB file cap.
3. **Auth is one shared API key.** No users, no orgs, no audit, no
   per-tenant data.
4. **Job store is in-memory with Postgres write-through.** Restarting
   the API loses live job state. No Alembic migrations — schema is
   `create_all`. Workspace tempdirs are never pruned.
5. **Frontend default is a Game Boy theme at 7–10px.** Studio theme
   exists and is genuinely good, but it's hidden behind a gear icon. No
   landing page, no onboarding, no toast system, no skeletons, silent
   auth failures, WCAG contrast fails.

---

## Roadmap

Six phases, ~4–5 months focused solo work. Ordered by what unblocks
revenue, not what's fun.

### Phase A — Foundations of trust (4–5 weeks)
Without these, nothing else matters because you can't onboard a second
user.

- **A1. Multi-tenant auth.** GitHub OAuth as primary identity (lines up
  with target users); user/org/workspace models. Pick Auth.js or Clerk;
  don't roll your own.
- **A2. Persistent job state.** Move the live job/task state into
  Postgres as the source of truth — kill the in-memory store. Add
  Alembic migrations now while the schema is small.
- **A3. Secrets per-tenant.** Encrypted storage for GitHub installation
  tokens, provider API keys. No more `GITHUB_TOKEN` env var as the
  universal credential.
- **A4. Observability minimum.** Structured JSON logs, request IDs,
  Sentry for the API, basic metrics endpoint.
- **A5. Workspace lifecycle.** TTL + disk quota on `/tmp/swarm-jobs`;
  cleanup job; per-tenant limits.

### Phase B — Real GitHub integration (3–4 weeks)
The pitch is "swarm on your repos." Make that true.

- **B1. GitHub App** (not PAT). Installation flow, per-installation
  tokens, scopes for `contents`, `pull_requests`, `issues`, `checks`.
- **B2. Repo connector UI.** "Connect repos" page that lists
  installations and lets a user pick which repos are usable.
- **B3. Real PR workflow.** Target any branch (not just `main`); draft
  PRs supported; PR body templates with task list + cost estimate;
  post-job review summary as a PR comment.
- **B4. Webhook listener.** `/github/webhook` with signature
  verification. Issue mention `@swarm fix this` → spawn job. PR comment
  `@swarm address this` → spawn retry job with comment as context.
- **B5. Check runs.** Surface job status as a GitHub Check on the PR
  (passing/failing/in-progress) — the "feels native" moment.

### Phase C — Code intelligence that earns its name (2–3 weeks)
The "ingestion" pipeline currently underdelivers. Either fix it or
stop selling it.

- **C1. Real embeddings.** Populate the `embedding` column at ingest
  time. Switch search to pgvector cosine.
- **C2. Incremental sync.** Use GitHub webhook `push` events to
  re-ingest only changed files.
- **C3. Private repo support.** Clone via installation token; never
  log it; ensure it never lands in agent context windows.
- **C4. Large-repo posture.** Streaming chunker, configurable
  file-size cap, exclude `node_modules`/`dist`/lockfiles by default.

### Phase D — Frontend polish for marketability (3–4 weeks)
The single biggest perception gap.

- **D1. Replace the default theme.** Studio (or a new "default")
  becomes the entry experience. Arcade/Pokémon/Tokyo stay as opt-in
  skins.
- **D2. Landing + onboarding.** Public marketing page at `/`, app
  moved to `/app`. First-run flow: connect GitHub → pick repos → enter
  provider key → run sample prompt.
- **D3. UX primitives.** Toast/notification system. Skeleton loaders.
  Proper empty states for every list. Inline error retry buttons.
  Auth-error modal with key-entry CTA.
- **D4. Mobile + a11y baseline.** Base font 14px minimum; WCAG AA
  contrast pass on default theme; visible focus rings; keyboard nav
  on stepper; mobile stepper variant.
- **D5. Settings as a real page.** Profile, org, GitHub connections,
  provider keys, model preferences, billing.
- **D6. Job timeline UI.** Treat a job like a recognizable artifact
  (PR-like detail view with shareable URL).

### Phase E — Deployment & ops story (2 weeks)
- **E1. Hosted single-tenant template.** Docker Compose hardened
  (env validation, healthchecks, no `:latest` tags) for self-host.
- **E2. Hosted multi-tenant.** Helm chart or Render/Fly/Railway
  templates. Postgres + Redis dependencies clearly versioned.
- **E3. Backups + rollback.** `pg_dump` cron with retention. PR
  idempotency so a retry doesn't double-post.
- **E4. CI/CD.** GitHub Actions: lint, test, build images, tag
  releases.

### Phase F — Go-to-market (ongoing)
- **F1. Pricing model.** Usage-based on agent minutes or token spend +
  a free self-host tier.
- **F2. Billing.** Stripe + usage metering.
- **F3. Docs site.** Astro/Starlight or Mintlify.
- **F4. Public sandbox.** Read-only demo running against a sample
  repo.
- **F5. Community registry.** Populate
  `aidancorrell/swarm-agent-registry/index.json`.

---

## Cut lines and risks

**Minimum viable cut** (~8–10 weeks): A + B + D6 + a stripped D1/D3.
C, the rest of D, E, and F follow as real users surface needs. Don't
build C2 (incremental ingest) until someone complains about
reingestion speed.

**Biggest risk:** GitHub App approval and OAuth flow are fiddlier than
they look. Start Phase B1 early in parallel with A.

**Biggest unlock:** Phase B4 (webhook → `@swarm fix this`). That's the
moment this becomes a product instead of a tool.

---

## Follow-ups left by stubs (USER ACTION REQUIRED)

Things scaffolded during A1 step 3 that need real values / decisions
before production. Each one is fine as-is for local dev with stub
values.

### A1.3-followup-1 — Register a real GitHub OAuth App
- Visit https://github.com/settings/applications/new
- Homepage URL: your deployed origin (e.g. `https://swarm.example.com`)
- Authorization callback URL:
  `https://<origin>/api/auth/callback/github` (and
  `http://localhost:3000/api/auth/callback/github` for local dev)
- Copy the Client ID + generated Client Secret into the env vars
  `GITHUB_OAUTH_CLIENT_ID` and `GITHUB_OAUTH_CLIENT_SECRET`.
- The stub values shipped with the scaffold are placeholders and will
  return "Invalid client" if someone tries to sign in.

### A1.3-followup-2 — Generate a real `AUTH_SECRET` for production
- Local dev placeholder is committed in `.env.example`, but production
  must use a long random string. Generate one with:
  `openssl rand -base64 48`
- It must match between the Next.js process (Auth.js signs with it)
  and the FastAPI process (decodes with it).

### A1.3-followup-3 — `/api/auth/swarm-token` rate limiting
- The route that mints API JWTs from Auth.js sessions has no rate limit
  yet. Add one (or run behind Cloudflare/nginx) before opening signups.

### A1.3-followup-4 — User-provisioning on first sign-in
- The Next.js OAuth callback currently relies on the backend already
  having a UserRecord row. We don't yet have an endpoint that idempotently
  creates `(user, personal org, default workspace, membership)` from a
  GitHub identity. Add one before A1 step 3 leaves "demo" status —
  otherwise newly-OAuth'd users hit a 403 from `/me`. Suggested name:
  `POST /auth/provision-user` (server-to-server, called by the Next.js
  layer with the API JWT it just minted for itself).

### A1.3-followup-5 — Workspace switcher polish
- The minimal switcher dropdown lands in the existing top bar without
  competing with the existing Settings gear. It does not yet support
  "create org" or "create workspace" — those land in Phase D5
  (Settings as a real page).

### A1.3-followup-6 — Drop the WorkspaceSwitcher into the UI — DONE
- Rendered in the top bar of `apps/web/app/page.tsx`, next to the
  Settings gear. In solo mode it renders the workspace name as a
  read-only chip; in multi-tenant mode it's a dropdown that triggers
  a reload on switch so workspace-scoped data refetches cleanly.

### A1.3-followup-7 — Frontend `pnpm install` is broken locally
- Corepack on the user's Node 23 ships a stale signing key, so
  `pnpm install` fails before any package is fetched. As a result
  `apps/web/node_modules` is empty and the frontend has not been
  typecheck-verified during the A1.3 scaffolding commit. Once
  corepack is updated (`npm i -g corepack@latest`) or a standalone
  pnpm is installed, run `pnpm install && pnpm --filter @swarm/web typecheck`
  and address any drift between the stubbed types and the real
  next-auth v5 signatures.

### Greenfield is a first-class flow (not just existing-repo)
- Landing copy leads with both paths. The /app flow now:
  - Renders a green "GREENFIELD" badge + target-dir picker on the
    plan page when no repo is connected.
  - Accepts `target_dir` on the job request so the orchestrator
    writes the scaffolded project to a user-chosen absolute path
    instead of `/tmp/swarm-jobs/...`. Tildes expand server-side.
  - `/app/jobs/[id]` shows the absolute workspace path
    prominently with a "Copy path" affordance — agents write to
    disk directly, the .zip download stays as a secondary
    "for sharing" option (caption updated to that effect).
  - The PromptForm cold-start now offers 4 curated sample prompts
    when the textarea is empty, so first-time greenfield users
    aren't staring at an empty box.

- Still on the punch list:
  1. **macOS "Open in Finder" / VS Code launch.** Today the
     artifact page has a Copy-path button; a one-click open
     would require a small native helper or a `swarm` CLI
     companion. Punted to Tier 3 "CLI polish."
  2. ~~Validate the target_dir path server-side.~~ Done in
     `apps/api/src/swarm_api/target_dir.py`:
     - Rejects empty / sensitive system paths
       (`/etc`, `/usr`, `/bin`, `/boot`, `/dev`, `/proc`, `/sys`,
       `/System`, `/Library`, `/var/db`, `/var/log`).
     - Honors `SWARM_TARGET_DIR_ROOTS` allowlist when set, for
       multi-tenant deployments.
     - Tilde expansion + path resolution happens server-side.
     - 400 from /jobs and /jobs/run with the rejection reason.
  3. ~~CLI affordance: `swarm scaffold "prompt" --to ./path`.~~
     Done — `packages/cli/src/swarm_cli/cli.py:scaffold_cmd` posts
     to /jobs/from-prompt with target_dir, polls until terminal,
     and prints the top-level entries that landed. Test coverage:
     happy path + failed-job → exit 2.

### E1-followup — Compose hardening polish
- The base `docker-compose.yml` is hardened (healthchecks on every
  service, `restart: unless-stopped`, env passthrough for every
  Phase A–C var with sensible defaults, pinned non-`:latest`
  tags, `web depends_on api: condition: service_healthy`). A dev
  override template lives at `compose.override.yml.example`.
- Still to do for a production hosting story:
  1. **Digest-pin image tags.** `pgvector/pgvector:pg16` and
     `redis:7.4-alpine` should reference specific
     `@sha256:…` digests so a registry-side retag can't change
     what we run.
  2. **Add a `swarm-sandbox` service or make the sandbox image
     a build target.** Today `make sandbox` builds the sandbox
     image locally; in compose-only deployments it has to be
     pulled or built separately.
  3. **Add resource limits** (`cpus`, `mem_limit`) so a runaway
     agent loop can't take down the host.

### D4-followup — Sweep absolute-pixel font sizes in components
- Studio base bumped to 15px; arcade themes still 10-13px (intentional
  retro aesthetic). What still needs auditing:
  1. Inline `style={{ fontSize: "0.65em" }}` (and similar hardcoded
     em / px values) in `apps/web/app/app/page.tsx` and several
     components shrinks text *below* the new 15px base, which
     re-creates the readability problem. Find-replace these to use
     a smaller set of named sizes that scale with the theme.
  2. Mobile sweep: `apps/web/components/AgentRoster.tsx` uses
     `overflow-x-auto` but the row content still gets cramped at
     narrow widths — switch to a stacked layout below `sm`.
  3. Test contrast across all 8 themes once `D4-pt2` lands.
     Studio + Washi pass; the dark themes (Terminal, Tokyo) need
     spot checks.

### D6-followup — Job artifact page polish
- The `/app/jobs/[id]` page reuses `JobView` and adds an
  artifact-style header (job id, status, PR / download CTAs).
  What's still missing:
  1. ~~Linkify from the home page job list.~~ Done — the
     RECENT JOBS panel on `/app` now navigates to
     `/app/jobs/[id]`.
  2. **Spec + plan tabs.** The page only renders the job
     execution. The spec markdown and the plan DAG that produced
     it are not surfaced. Easy add once B4-spawn-followup-2
     (persist intermediate artifacts) lands.
  3. **Replay / continue-from-here.** No CTA to fork a new job
     from this one with a tweaked prompt. Useful for greenfield
     iteration ("the scaffold's almost right, but…").

### D5-followup — Remove the legacy SettingsPanel dropdown
- The dedicated settings route lives at `/app/settings` and covers
  identity, workspaces, GitHub installations, secrets, theme, and
  the legacy API-key. The old gear-dropdown `SettingsPanel` is still
  rendered next to the new "⚙ SETTINGS" link for theme/key quick
  access. Drop the dropdown once we're confident the new route
  covers everything users reach for in practice.

### D2-followup — Landing polish + sign-in routing
- The landing page at `/` is intentionally dependency-light (no
  client components, no fetches). What it still needs before being
  shippable as a marketing surface:
  1. Screenshot or short demo loop in the hero.
  2. Pricing strip once F1 (pricing model) lands.
  3. Replace the placeholder `★ swarm` wordmark with a real logo.
  4. Add `/docs` route + content (today the GitHub README is the docs).
  5. Route gating: when the visitor has an Auth.js session, auto
     redirect from `/` to `/app`. Needs `middleware.ts` —
     A1.3-followup-8 covers this for the unauth direction; this is
     the auth direction.
- The interactive app moved from `/` to `/app`; users with bookmarks
  to `/` get the marketing page now. Add a noscript redirect or a
  small "Open the app →" banner if bookmark breakage matters.

### D3-followup — Adopt Toast + Skeleton primitives at call sites
- The primitives ship in `apps/web/components/Toast.tsx` +
  `apps/web/components/Skeleton.tsx` and the layout wraps the app in
  `<ToastProvider>`. The hook is `useToast()`.
- Call sites to migrate (each is a small client-component edit):
  1. `PromptForm.tsx` — surface architect-stream errors via
     `toast.error(...)` instead of swallowing or inline-printing.
  2. `SpecEditor.tsx` / `PlanView.tsx` — replace the blinking-cursor
     loading text with `<SkeletonList rows={3} />` while streaming.
  3. `JobView.tsx` — toast on `job.completed` (success) and
     `job.failed` (error with replay action).
  4. `SettingsPanel.tsx` — toast "API key saved." instead of silent
     save; toast on workspace switch.
  5. `RegistryBrowser.tsx` — `<SkeletonList />` during registry fetch
     instead of the "█ LOADING REGISTRY…" line.

### A1.3-followup-8 — Route gating
- When `AUTH_SECRET` is set on the backend, the frontend should
  redirect unauthenticated users to `/sign-in` instead of letting
  the main page render and silently 401 every API call. Simplest
  shape: a `middleware.ts` that checks for the Auth.js cookie. Add
  this before exposing the deployment to anyone.

### B1-followup-1 — Register the GitHub App
- https://github.com/settings/apps/new
- Setup URL: `$PUBLIC_ORIGIN/github/install/callback`
- Webhook URL: `$PUBLIC_ORIGIN/github/webhook` (use ngrok locally)
- Permissions: `contents:write`, `pull_requests:write`,
  `issues:read`, `checks:write`
- Subscribe to events: `issue_comment`, `pull_request`,
  `pull_request_review_comment`, `installation`,
  `installation_repositories`
- Copy the App ID + download the .pem private key into
  `GITHUB_APP_ID` + `GITHUB_APP_PRIVATE_KEY`. Set `GITHUB_APP_NAME`
  to the URL slug (the bit after `github.com/apps/`).

### B3-followup — Swap the PR-open flow to installation tokens
- `apps/api/src/swarm_api/github.py` still uses the global
  `GITHUB_TOKEN` PAT. Replace with per-workspace installation tokens
  via `github_app.installation_token(...)`:
  1. Job route accepts a `github_installation_id` (or derives it from
     the active workspace's first installation).
  2. `push_branch_and_open_pr` takes the installation token instead
     of a PAT.
  3. Accept a `target_branch` (today it hardcodes `main`).
  4. Add draft-PR support + a richer PR body (task list, cost
     estimate, link back to the job page).
  5. Post a follow-up review comment when the job finishes.

### B4-spawn-followups — `@swarm` mention plumbing polish
- The end-to-end `@swarm <prompt>` flow now works: the webhook spawns
  the full architect → planner → orchestrator pipeline via
  `auto_pipeline.run_full_pipeline()` and posts a follow-up comment
  on the originating issue / PR.
- Remaining gaps that need attention before this is "production":
  1. **PR-review-comment dispatch currently spawns a fresh job**, not
     a task retry on an existing one. Wire it to look up the related
     JobRun (by branch / head_sha) and call `Orchestrator.retry_task`
     instead, so feedback comments don't re-run the whole pipeline.
  2. ~~Intermediate spec/plan aren't persisted~~ — they were
     persisted on `JobRecord.spec` / `JobRecord.plan_json` since A2;
     just not exposed. Now surfaced via `GET /jobs/<id>/spec`
     (markdown) and `GET /jobs/<id>/plan` (validated Plan JSON).
     `apps/web/lib/api.ts` has `getJobSpec` / `getJobPlan` bindings
     too. The Spec/Plan/Execution tabs on the artifact page are the
     next visible UX step, but that's UI work and waits until the
     UI can be visually verified.
  3. **No deduplication / per-installation rate-limit**: a malicious
     `@swarm` storm in one issue spawns unbounded background jobs.
     Add a per-installation concurrency cap before opening to public
     installs.
  4. **No "🤖 acknowledged" comment** before the pipeline starts —
     today the GitHub user just sees nothing for a while. Cheap
     polish: post a "working on it" comment as soon as the webhook
     handler fires.

### C1-followup — Drop the `semantic=true` query param
- Auto-embed at ingest now works (`embed=true` flag on POST /repos).
  Once enough repos in the wild have embeddings, drop the
  `semantic=true` query param from /repos/{id}/search and pick the
  path automatically based on whether any chunk in the repo has a
  non-null embedding.
- Frontend ingest form should expose the `embed` flag as a
  checkbox with a short cost-warning tooltip ("~$0.02 per million
  tokens; depends on repo size"). Not yet wired in
  `apps/web/components/RepoSelector.tsx`.

### B5-followup — Wire Check Runs into the orchestrator
- `github_app.create_check_run(...)` and `update_check_run(...)`
  helpers exist now. Wire them into the orchestrator:
  - On job start: `create_check_run(status="in_progress", name="swarm/<job_id>")`
  - On task state transition: `update_check_run` with summary
  - On job terminal: `update_check_run(status="completed",
    conclusion=success|failure)`
- Needs the job to know its `head_sha` — capture it at the moment we
  push the branch (currently in `push_branch_and_open_pr`). Easiest:
  return the SHA alongside the PR URL, then call `create_check_run`
  immediately after the PR is opened.
- Requires the App's `checks:write` permission (already in the
  recommended permissions list above).
