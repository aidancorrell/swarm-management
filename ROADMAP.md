# ROADMAP

Path from late-stage MVP to a credibly open-source, quality product.
Companion to `PROJECT_PLAN.md` (which owns the historical phases 0–5).

The plan is now structured around **OSS readiness**: what blocks
publishing the repo, what makes it look amateur if shipped without,
and what makes it a real product over the next few months. Old
follow-ups from the pre-OSS roadmap are folded in where they belong.

---

## Where we are (2026-06-07)

**Verdict:** strong technical core, OSS shell missing.

- 292 backend tests pass; ruff clean; OpenAPI snapshot committed.
- Orchestrator + multi-provider routing + sandbox + smart retry are
  solid.
- Frontend has **never been typechecked locally** since the A1.3
  scaffolding push — CI is the only thing protecting it.
- License is **TBD** in README, so the code is technically
  all-rights-reserved by default. **Public release is illegal in spirit
  until this is fixed.**
- GitHub App not yet registered — Phase B features (real PR-open flow,
  `@swarm` mentions in production) are latent.
- Several routes (`/repos/{id}/embed`, `/jobs/from-prompt`,
  `/api/auth/swarm-token`, `/github/webhook`) have **no rate limits**.

---

## OSS readiness, in phases

Six phases, ordered by what unblocks a credible launch. Phase 0 is the
hard legal/governance gate; Phase 1 is the quality minimum; Phase 2
makes the product actually useful end-to-end; Phase 3 polishes; Phase 4
is production trust; Phase 5 is community / GTM.

### Phase 0 — Legal & community gate (must ship before any public push)

These are the "you cannot have a public OSS repo without them" items.
Most are paperwork.

- **P0.1 LICENSE.** Apache 2.0 at the repo root + `license` field in
  `pyproject.toml`. Without this the repo is all-rights-reserved.
- **P0.2 SECURITY.md.** Vulnerability disclosure address + handling
  policy. The project handles API keys, Fernet-encrypted secrets,
  GitHub installation tokens, and runs sandboxed code — you *will*
  get reports.
- **P0.3 CODE_OF_CONDUCT.md.** Contributor Covenant 2.1 verbatim.
- **P0.4 CONTRIBUTING.md.** Dev-env setup (link `docs/quickstart.md`),
  test commands, commit convention (we already use conventional
  commits), agent-schema review gate, AI-generated PR policy.
- **P0.5 CHANGELOG.md.** Keep-a-Changelog format. Starts at
  `[Unreleased]`.
- **P0.6 `.github/` community plumbing.**
  - `ISSUE_TEMPLATE/` — bug, feature request, agent submission, config.yml.
  - `PULL_REQUEST_TEMPLATE.md` — tests added, ROADMAP updated, ruff
    clean checklist.
  - `CODEOWNERS` — `* @aidancorrell` for now.
  - `dependabot.yml` — pip, npm, github-actions, weekly.
- **P0.7 README rewrite.** Drop the internal-shaped phase status; lead
  with what the product does, a screenshot slot, why it's different.
  Move phase status to ROADMAP.

### Phase 1 — Quality minimum before announcing

The "this isn't a toy" layer. Each item is small; together they
materially raise perceived quality.

- **P1.1 Pre-commit config.** Ruff lint + format, check-merge-conflict,
  check-yaml, end-of-file-fixer, trailing-whitespace.
- **P1.2 Fail-loud on stub OAuth creds.** `apps/web/auth.ts` should
  throw at module load when `AUTH_SECRET` is set but
  `GITHUB_OAUTH_CLIENT_ID`/`_SECRET` are still the
  `stub-…-replace-me` defaults. Today they silently render
  "Invalid client" on the callback.
- **P1.3 Fail-loud on `AUTH_SECRET` mismatch.** Backend should refuse
  to start in multi-tenant mode if `AUTH_SECRET` looks like the
  dev placeholder.
- **P1.4 Frontend typecheck baseline.** Fix corepack/pnpm locally
  (see "Things only you can do" below), run `pnpm typecheck`, resolve
  drift between the stubbed types and the real next-auth v5
  signatures. **(Closes A1.3-followup-7.)**
- **P1.5 Rate-limit the public-facing routes** before any signups can
  open. Per-IP for `/api/auth/swarm-token`, per-installation for
  `/github/webhook`, per-workspace for `/jobs/from-prompt`.
  **(Closes A1.3-followup-3, B4-spawn-followup-3.)**
- **P1.6 Background-task the `/repos/{id}/embed` endpoint** so a
  thousand-chunk repo can't block the request loop for minutes.
- **P1.7 Frontend route-gating middleware.** `apps/web/middleware.ts`
  redirects unauthenticated users to `/sign-in` when `AUTH_SECRET`
  is set instead of letting the app render and silently 401 every
  API call. **(Closes A1.3-followup-8.)**
- **P1.8 mypy / pyright baseline** on the API and core packages.
  Even `strict_optional = true` only is a step up.
- **P1.9 Coverage report.** `pytest --cov` + Codecov badge.
- **P1.10 Release workflow.** Tag → build + push Docker images to
  GHCR (`ghcr.io/aidancorrell/swarm-api:0.1.0`,
  `ghcr.io/aidancorrell/swarm-web:0.1.0`) → GitHub Release with
  changelog body.

### Phase 2 — Real product, not demo

The big roadmap items that make the README's promises true.

- **P2.1 Register the GitHub App** (B1-followup-1). Permissions,
  webhook URL, copy App ID + PEM into env.
- **P2.2 Installation-token PR flow** (B3-followup). Replace the
  global `GITHUB_TOKEN` PAT path with per-workspace installation
  tokens, accept `target_branch` and `draft` parameters, post a
  follow-up review comment when the job finishes.
- **P2.3 `@swarm` mention → task retry, not fresh job**
  (B4-spawn-followup-1). Look up the related JobRun by branch /
  head_sha and call `Orchestrator.retry_task` instead of re-running
  the whole pipeline.
- **P2.4 "🤖 acknowledged" comment** on `@swarm` mention before the
  pipeline starts (B4-spawn-followup-4).
- **P2.5 Spec/Plan/Execution tabs on `/app/jobs/[id]`**
  (B4-spawn-followup-2, D6-followup #2). Backend endpoints
  (`/jobs/<id>/spec`, `/jobs/<id>/plan`) already exist; UI lift only.
- **P2.6 Check runs wired into the orchestrator** (B5-followup).
  `create_check_run` on job start, `update_check_run` on transitions,
  conclusion on terminal.

### Phase 3 — UX polish for a credible v1

- **P3.1 Toast + Skeleton primitive migration** (D3-followup). Five
  call sites: PromptForm, SpecEditor/PlanView, JobView, SettingsPanel,
  RegistryBrowser.
- **P3.2 Drop legacy SettingsPanel dropdown** (D5-followup) once
  `/app/settings` covers everything.
- **P3.3 Mobile + WCAG AA pass on Studio theme** (D4-followup).
  Base font, focus rings, color-contrast across all 8 themes.
- **P3.4 Hero screenshot + real logo + `/docs` route in Next**
  (D2-followup). Replace placeholder `★ swarm` wordmark.
- **P3.5 Sweep absolute-pixel font sizes** in older components
  (D4-followup #1).
- **P3.6 Replay / continue-from-here CTA** on job artifact page
  (D6-followup #3).

### Phase 4 — Production trust

- **P4.1 Backups + idempotent PR open** (E3). `pg_dump` cron with
  retention; PR-open dedup so retries don't double-post.
- **P4.2 Image digest pinning** in compose (E1-followup #1) — replace
  `pgvector/pgvector:pg16` etc. with `@sha256:…` references.
- **P4.3 Resource limits in compose** (E1-followup #3). `cpus`,
  `mem_limit` so a runaway agent loop can't take down the host.
- **P4.4 Sandbox in compose** (E1-followup #2). Either a service
  entry or a build target so deployers don't have to remember
  `make sandbox`.
- **P4.5 Helm chart / Render / Fly templates** (E2). Single biggest
  community-growth lever for infra OSS.
- **P4.6 Sentry actually configured.** Already an opt-in extra;
  document the DSN flow so self-hosters don't run blind.

### Phase 5 — Go-to-market

- **P5.1 Docs site** (F3). Astro/Starlight or Mintlify; until then
  the `/docs` route in Next from P3.4 carries the load.
- **P5.2 Public read-only demo** (F4). Sandboxed demo against one
  curated repo.
- **P5.3 Populate community registry** (F5) —
  `aidancorrell/swarm-agent-registry/index.json`.
- **P5.4 Pricing model + Stripe billing** (F1, F2). Usage-based on
  agent minutes / token spend, plus a free self-host tier.
- **P5.5 VS Code extension** (P4.E from original plan). Lowest
  priority.

---

## Things only you can do (UI / external / decisions)

These are blocked on either a UI step (GitHub.com, your laptop) or a
decision Claude shouldn't make unilaterally. **Each lists the exact
action + where.**

### Block 1 — Repo + license (do these before Phase 0 PR merges)

| What | Where | How |
|---|---|---|
| **Decide license** | Project-wide | Claude has staged **Apache 2.0** by default — Apache's patent grant is the standard for OSS infra (Temporal, Dagster, OpenTelemetry all use it). If you want MIT/AGPL instead, edit `LICENSE` + `pyproject.toml`'s `license` field. |
| **Repo rename** | github.com/aidancorrell/swarm-management → `…/swarm` (or your final name) | GitHub: repo Settings → top of page → "Rename". Update README clone command + `registry_url` default in `apps/api/src/swarm_api/config.py`. |
| **Squat the PyPI / npm names** | pypi.org, npmjs.com | Reserve `swarm-orchestrator` (or whichever name you pick) so a Phase 1.10 release workflow can publish to it later. |

### Block 2 — Local dev environment (Phase 1 blocker)

| What | Where | How |
|---|---|---|
| **Fix corepack/pnpm so `pnpm install` works** | Your laptop | Two options: (a) `npm i -g corepack@latest`, or (b) `brew install pnpm` and stop using corepack. Then `pnpm install && pnpm --filter @swarm/web typecheck` — and fix any drift. CI is unaffected. |

### Block 3 — GitHub App + OAuth App (Phase 2 blocker)

These need GitHub.com UI clicks. Already documented in
`docs/github-app-setup.md`; restated here so you don't have to grep.

| What | Where | How |
|---|---|---|
| **Register the OAuth App** (Auth.js sign-in) | https://github.com/settings/applications/new | Callback: `https://<prod-host>/api/auth/callback/github` AND `http://localhost:3000/api/auth/callback/github` for local dev. Copy Client ID + Secret into `GITHUB_OAUTH_CLIENT_ID` / `_SECRET`. |
| **Register the GitHub App** (PR opening + `@swarm` mentions) | https://github.com/settings/apps/new | Setup URL: `$PUBLIC_ORIGIN/github/install/callback`. Webhook URL: `$PUBLIC_ORIGIN/github/webhook` (ngrok locally). Permissions: `contents:write`, `pull_requests:write`, `issues:read`, `checks:write`. Subscribe to: `issue_comment`, `pull_request`, `pull_request_review_comment`, `installation`, `installation_repositories`. Copy App ID + `.pem` private key into `GITHUB_APP_ID` + `GITHUB_APP_PRIVATE_KEY`; set `GITHUB_APP_NAME` to the URL slug. |
| **Generate `AUTH_SECRET`** | Local shell | `openssl rand -base64 48`. Same value must be set in both the Next.js process env and the FastAPI process env. |
| **Generate `SECRETS_MASTER_KEY`** | Local shell | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Until set, `/secrets` writes return 503. |
| **Set `PUBLIC_ORIGIN`** | Prod env | e.g. `https://swarm.example.com`. Use the ngrok URL locally. |

### Block 4 — Phase 3 polish that needs visual eyes

These are the items I can't reliably verify in remote-control mode.
Each links to the relevant Phase 3 entry above.

| What | Where | Why you |
|---|---|---|
| **Hero screenshot for landing / README** | Capture from `/app/jobs/<id>` mid-run on Studio theme | Single biggest first-impression lever. Drop the file in `docs/assets/hero.png` and reference from README. |
| **Replace placeholder `★ swarm` wordmark with a real logo** | `apps/web/app/page.tsx` + favicon | Even a wordmark in a single weight is fine for v1. |
| **Verify Toast/Skeleton migration didn't regress any page** | Browser, after P3.1 lands | Walk PromptForm → SpecEditor → PlanView → JobView → SettingsPanel → RegistryBrowser. |
| **WCAG AA contrast spot check on all 8 themes** | Browser devtools or axe extension | Tokyo and Terminal are the at-risk ones per existing notes. |

### Block 5 — GitHub repo settings (do once)

| What | Where | How |
|---|---|---|
| **Enable Discussions** | Repo Settings → Features → "Discussions" | The CONTRIBUTING.md and issue-template config point users there for questions. |
| **Protect `main`** | Settings → Branches → "Add rule" | Require PR review, require CI status checks (the `python` and `web` jobs from `.github/workflows/ci.yml`). |
| **Add repo "About" topics** | Repo home → ⚙ next to "About" | Topics: `ai-agents`, `agentic`, `llm`, `code-generation`, `self-hosted`, `fastapi`, `nextjs`. Crucial for discovery. |
| **Add SPDX badge / topics** | README | Once LICENSE lands, add `![License](https://img.shields.io/github/license/aidancorrell/swarm)` to the README header. |
| **Decide community channel** | Discord / Slack / GitHub Discussions only? | Reflect choice in CONTRIBUTING.md (currently points at Discussions only). |

---

## Cut lines and risks

- **Minimum viable cut for "publishable" (~1 week solo):** Phase 0 +
  pre-commit + fail-loud + middleware. Everything else can land in
  follow-up PRs once the repo is public.
- **Minimum viable cut for "useful" (~3–4 weeks):** the above + Phase 2.
- **Biggest risk:** GitHub App approval is fiddlier than it looks.
  Start P2.1 in parallel with Phase 1 so the App registration is
  ready when the code is.
- **Biggest unlock:** P2.3 — `@swarm` mention dispatches a task retry
  on an existing job instead of a brand-new pipeline. That's the
  moment this becomes a product.

---

## Historical: closed-out follow-ups from the pre-OSS roadmap

The "Follow-ups left by stubs" section from the previous ROADMAP is
preserved below for reference, but every entry that's still active has
been mapped into a Phase 0–5 item above. New PRs should reference the
**P*.X** ids; the old `A1.3-followup-N` ids stay valid for grepping
historical commit messages.

### A1.3-followup-1 — Register a real GitHub OAuth App
→ See Block 3 above.

### A1.3-followup-2 — Generate a real `AUTH_SECRET` for production
→ See Block 3 above.

### A1.3-followup-3 — `/api/auth/swarm-token` rate limiting
→ Folded into **P1.5**.

### A1.3-followup-4 — User-provisioning on first sign-in
→ Already landed (see `apps/api/src/swarm_api/routes/provision.py`).
Closed.

### A1.3-followup-5 — Workspace switcher polish
→ Folded into Phase 3 (D5 surface).

### A1.3-followup-6 — Drop the WorkspaceSwitcher into the UI — DONE
→ Already landed. Closed.

### A1.3-followup-7 — Frontend `pnpm install` is broken locally
→ Folded into **P1.4** + Block 2.

### A1.3-followup-8 — Route gating
→ Folded into **P1.7**.

### B1-followup-1 — Register the GitHub App
→ Folded into **P2.1** + Block 3.

### B3-followup — Swap the PR-open flow to installation tokens
→ Folded into **P2.2**.

### B4-spawn-followups
1. PR-review-comment dispatch → task retry → **P2.3**.
2. Persist spec/plan as artifacts → done (endpoints exist); UI lift
   → **P2.5**.
3. Per-installation rate limit → **P1.5**.
4. "🤖 acknowledged" comment → **P2.4**.

### B5-followup — Wire Check Runs into the orchestrator
→ Folded into **P2.6**.

### C1-followup — Drop the `semantic=true` query param
→ Deferred (low priority; harmless until enough repos are embedded).

### D2-followup — Landing polish + sign-in routing
→ Folded into **P3.4**.

### D3-followup — Adopt Toast + Skeleton primitives at call sites
→ Folded into **P3.1**.

### D4-followup — Sweep absolute-pixel font sizes in components
→ Folded into **P3.5**.

### D5-followup — Remove the legacy SettingsPanel dropdown
→ Folded into **P3.2**.

### D6-followup — Job artifact page polish
→ Folded into **P2.5** (tabs) + **P3.6** (replay CTA).

### E1-followup — Compose hardening polish
→ Folded into **P4.2** + **P4.3** + **P4.4**.

### Greenfield first-class
→ Already landed end-to-end. Closed.
