# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
from `0.1.0` onward.

## [Unreleased]

## [0.1.0] — 2026-06-09

First public release. The project has been merged from
`swarm-management` private development into a community-OSS repo:
MIT-licensed, full community files, multi-arch Docker images on
GHCR, and a Helm chart for k8s self-host. The orchestrator, multi-
provider routing, sandbox, embeddings, and CLI are stable; the
GitHub-App-driven `@swarm` mention pipeline is implemented but
deferred behind App registration.

### Highlights

- **Greenfield + local-repo first-class** — `swarm scaffold "…" --to <path>`
  writes a new project to disk; existing-repo mode opens a PR via
  `GITHUB_TOKEN` PAT or (when registered) a GitHub App installation
  token.
- **7 built-in agents** in `packages/agents/builtin/` — architect,
  planner, scaffolder, backend-coder, frontend-coder, tester,
  reviewer. Plus 3 community agents (`rust-coder`,
  `python-test-writer`, `docs-writer`).
- **Multi-provider** — Anthropic, OpenAI, Google Gemini, local
  Ollama, with smart retry on 429/5xx and per-agent model overrides.
- **Sandbox** — `direct` (host process, local dev) or `docker`
  (`--network none`, per-tool ephemeral container).
- **Multi-tenant + solo modes** — solo mode (no `AUTH_SECRET`) is
  zero-config self-host; multi-tenant mode uses Auth.js GitHub
  OAuth + per-workspace Fernet-encrypted secrets.
- **Observability** — structured JSON logs with request IDs,
  Prometheus `/metrics`, opt-in Sentry, `/health` + `/ready`.
- **Rate limits** — in-process token-bucket guards on
  `/jobs/from-prompt` and `/github/webhook`. Disable for tests with
  `SWARM_RATE_LIMIT_DISABLED=1`.

### Distribution

- **Docker images** on GHCR:
  `ghcr.io/aidancorrell/swarm-{api,web,sandbox}:0.1.0` and
  `:latest`. Multi-arch (linux/amd64 + arm64).
- **Helm chart** at `helm/swarm/` for k8s self-host. Postgres +
  Redis in-cluster by default; opt in to managed via
  `externalDatabase.url` / `externalRedis.url`.
- **Docker Compose** at `docker-compose.yml` with digest-pinned
  third-party images, per-service resource limits, healthchecks on
  every service.
- **Reproducible image builds** — `apps/api/Dockerfile` installs from
  `uv.lock` (`--frozen`) with the full uv workspace copied in;
  `apps/web/Dockerfile` installs from the committed `pnpm-lock.yaml`
  (`--frozen-lockfile`). A root `.dockerignore` keeps `.git`,
  `node_modules`, and local env files out of the build context.

### OSS shell

- **MIT license** + SPDX in every workspace member's
  `pyproject.toml` / `package.json`.
- **Community files**: SECURITY.md (private disclosure via GitHub
  Security Advisories), CODE_OF_CONDUCT.md (Contributor Covenant
  2.1), CONTRIBUTING.md, CHANGELOG.md, issue/PR templates,
  CODEOWNERS, Dependabot.
- **Contributor walkthroughs** in `docs/`: writing an agent, adding
  a provider, adding a tool.

### Tests + quality

- **305+ backend tests pass** across `apps/api`, `packages/core`,
  `packages/sdk`, `packages/cli`. 69% line coverage.
- **mypy** runs in CI with no errors; permissive baseline tightens
  incrementally.
- **Frontend typecheck + lint** clean. /docs prerenders all 8
  markdown files as static HTML at build time.
- **Pre-commit** hooks: ruff, file hygiene, detect-private-key,
  large-file guard.

### Known limitations

- **GitHub App** is implemented (webhooks, installation tokens,
  `@swarm` mention dispatch, Check Runs) but **not yet registered**
  for the canonical instance. Self-hosters can register their own
  per `docs/github-app-setup.md`.
- **`@swarm` mention on PR review comments** spawns a fresh job
  rather than retrying the related task. Tracked.
- **Logo / hero asset / mobile `/app` composition** are placeholders
  pending a visual design pass.
- **No hosted multi-tenant deployment** — this is a self-host-first
  community project. Hosted-product items (signups, billing,
  pricing, public demo) are intentionally out of scope.

[0.1.0]: https://github.com/aidancorrell/swarm-management/releases/tag/v0.1.0

### Frontend polish (Phase 3, code-side items)

- **P3.5** — Replaced the last 10 inline px/em font-sizes in
  `apps/web/app/app/page.tsx` with `--ds-text-*` design tokens. Also
  swapped legacy color tokens (`var(--red-bright)`, `var(--text-dim)`,
  `var(--green-bright)`) for `--ds-*` equivalents on the surfaces
  touched.
- **P3.2** — Deleted the legacy `SettingsPanel` dropdown
  (`apps/web/components/SettingsPanel.tsx`) and its render site in
  the `/app` top bar. `/app/settings` now owns identity, workspaces,
  GitHub, secrets, theme, and the legacy API-key entry.
- **P3.4 (`/docs` route)** — New Next.js route renders
  `docs/*.md` at `/docs` (index) and `/docs/<slug>`. All 8 docs
  pre-render to static HTML at build time. Markdown styled by a new
  `.ds-prose` class in `globals.css` (headings, lists, blockquotes,
  tables, code). Top-nav + footer wired. Each rendered page links
  back to GitHub for "Edit on GitHub" PRs.
- **P3.1 — Toast + Skeleton migration**, five call sites:
  - **PromptForm errors** → routed via `runArchitect`/`runPlanner`
    in the `/app` monolith; each catches surface a `toast.error(...)`
    with a Retry action.
  - **JobView terminal events** → new `notifyJobTerminal` helper in
    `/app/page.tsx` fires `toast.success("Job completed.")` or
    `toast.error("Job failed.")` with an "Open job" action.
  - **SpecEditor empty-streaming state** → blinking placeholder
    replaced with `SkeletonRow`s shaped like a spec (heading +
    paragraphs).
  - **PlanView empty-streaming state** → same pattern, shaped like a
    DAG outline.
  - **RegistryBrowser loading state** → "█ LOADING REGISTRY…"
    replaced with `<SkeletonList rows={4} rowHeight="3rem" />`.
    Install errors now also raise `toast.error` with Retry.
  - **Repo ingest failures** → `toast.error`.

### Quality follow-on (post-PR #2)

- **P1.8 ratchet** — All 11 real mypy errors fixed:
  - `Provider` protocol: dropped `async def` from `complete`. The
    implementations are async generators; the protocol type now
    matches (`def complete(...) -> AsyncIterator[str]`). Fixes 5
    "incompatible type" errors in `deps.py` + `auto_pipeline.py`.
  - `registry.py`: defensive None-check on
    `community_registry.source(agent.id)` before passing to
    `AgentRegistry.add(source=...)`.
  - `code_search.py`: `CodeSearchTool.input_schema` no longer
    `ClassVar` (matches `ReadFile`/`WriteFile`/`ListFiles`
    convention).
  - `jobs.py` retry route: bind `entry.plan` to a local after the
    None-guard so mypy can narrow across the BackgroundTask closure.
  - `main.py` resume hook: extracted `build_provider_registry()` in
    `deps.py` (non-HTTP, returns the registry as-is) and use it
    instead of passing a raw `AsyncAnthropic` SDK client to
    `AgentRuntime`. Latent bug: resumed jobs with non-Anthropic
    agents would have failed at runtime under the old shape.
  - CI now runs `uv run mypy` without `continue-on-error`.
- **C1-followup closed** — `/repos/{repo_id}/search` auto-picks
  semantic vs ILIKE based on whether the repo has any chunks with a
  non-null embedding. `?semantic=true|false` becomes an explicit
  override; default behaviour Just Works after a `?embed=true` ingest.
  New helper `repo_has_embeddings(repo_id)` in `repo_store.py`.
- **swarm-agent CLI** — added `swarm-agent new <id> --community` to
  drop the agent under `packages/agents/community/` when run from
  inside the repo. Walks up from cwd to find the dir; errors clearly
  if not found. 4 new tests. (The CONTRIBUTING.md / docs referenced
  this flag — now it actually exists.)

### Added
- MIT license at the repo root and SPDX metadata in `pyproject.toml`.
- `SECURITY.md` with a private-disclosure path via GitHub Security
  Advisories.
- `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1).
- `CONTRIBUTING.md` covering dev setup, commit conventions, the agent
  schema gate, and the AI-PR policy.
- `.github/` community plumbing: bug / feature / agent-submission issue
  templates, PR template, `CODEOWNERS`, and Dependabot config for pip,
  npm, and github-actions.
- `.pre-commit-config.yaml` running ruff and basic file hygiene checks.
- Fail-loud guard in `apps/web/auth.ts`: throws at module load when
  `AUTH_SECRET` is set but `GITHUB_OAUTH_CLIENT_ID` / `_SECRET` are
  still the `stub-…-replace-me` defaults.
- Phased `ROADMAP.md` rewrite (Phases 0–5) replacing the day-by-day
  list with referenceable `P*.X` ids.
- README rewritten for new readers — leads with what the product does
  and a screenshot slot instead of an internal phase-status table.

### Changed
- `README.md` — phase-status content moved to `ROADMAP.md`.

### Verified
- Frontend typecheck baseline: `pnpm --filter @swarm/web typecheck`
  and `pnpm --filter @swarm/web lint` both run clean on pnpm 9.12.3
  (matches CI). Closes P1.4.
- Fail-loud guard smoke-tested via `next build`: solo mode (no
  `AUTH_SECRET`) builds cleanly; multi-tenant mode with stub OAuth
  creds aborts the build with the expected error message pointing at
  the GitHub OAuth App registration.

### Roadmap progress (Phase 1 batch)
- **P1.3** — Backend `assert_auth_secret_is_real()` rejects known
  placeholder values for `AUTH_SECRET` at `create_app()` time. Pairs
  with the frontend P1.2 guard. 9 new tests.
- **P1.6** — `/repos/{id}/embed` is now a 202-returning endpoint that
  enqueues a FastAPI BackgroundTask, then returns immediately with
  `{status, repo_id, chunks_pending}`. The synchronous version
  blocked the request loop for minutes on big repos. 3 new tests.
- **P1.9** — `pytest-cov` available for local coverage runs
  (`uv run pytest --cov`). Current baseline: 69.0% line coverage
  across 300 tests. No Codecov / hosted-coverage integration —
  passing CI is the project's quality signal, not a hosted badge.
- **P1.10** — Release workflow (`.github/workflows/release.yml`).
  Tag a `v*` commit and CI builds + pushes
  `ghcr.io/<owner>/swarm-{api,web,sandbox}:<tag>` (linux/amd64 +
  arm64) and drafts a GitHub Release with auto-generated notes.

### Phase 4 progress
- **P4.2** — Postgres + Redis images digest-pinned in
  `docker-compose.yml` (pinned 2026-06-07).
- **P4.3** — Per-service `cpus` + `memory` limits on `api` and `web`
  in `docker-compose.yml`. Overridable via env
  (`API_CPU_LIMIT`/`API_MEMORY_LIMIT`/etc.). Defaults are conservative.
- **P4.4** — Sandbox image builds as a compose service (`sandbox`,
  `profiles: ["build-only"]`). Deployers no longer have to remember
  `make sandbox` separately; `compose --profile build-only build
  sandbox` does it.
- **P4.5** — Minimal Helm chart at `helm/swarm/`. Postgres + Redis
  in-cluster by default; opt in to managed services via
  `externalDatabase.url` / `externalRedis.url`. `helm lint` clean.
- **P4.6** — `docs/observability.md` documents structured logs,
  `/metrics`, `/health` vs `/ready`, the Sentry opt-in, and what
  swarm deliberately doesn't ship (no telemetry phone-home, no
  bundled exception reporter, no hosted dashboard).

### Phase 1 progress (this batch)
- **P1.5** — In-process token-bucket rate limiter
  (`apps/api/src/swarm_api/rate_limit.py`). Wired into
  `/jobs/from-prompt` and `/github/webhook`. 5 new tests.
- **P1.8** — Permissive mypy baseline. Advisory in CI
  (`continue-on-error`). 5 stale `# type: ignore` comments removed
  along the way.

### Community-OSS additions
- **C1** — Three real example agents in
  `packages/agents/community/`: `rust-coder`,
  `python-test-writer`, `docs-writer`. Each ships YAML + system
  prompt + validates with `swarm-agent validate`. Plus a README.
- **C2** — Three contributor walkthroughs in `docs/`: writing an
  agent, adding a provider, adding a tool. Linked from
  `CONTRIBUTING.md` and the README.

### ROADMAP
- Rewritten to drop **Phase 5 (GTM)** entirely. Recast as a
  community-OSS plan: Phase 0 (legal/community gate, done), Phase 1
  (v0.1.0 release gate), Phase 2 (GitHub App, deferred), Phase 3 (UX
  polish), Phase 4 (self-hoster trust). Plus a new "Community-OSS
  additions" section: example agent gallery, contributor walkthroughs,
  good-first-issue triage pass.

### Notes
This release is pre-1.0; the public API surface and CLI flags may
still change.

[Unreleased]: https://github.com/aidancorrell/swarm-management/compare/v0.1.0...HEAD
