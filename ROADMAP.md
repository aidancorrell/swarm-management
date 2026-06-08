# ROADMAP

Path to a credibly open-source, quality community project.
Companion to `PROJECT_PLAN.md` (which owns the historical phases 0–5).

This is a **community OSS project**, not a hosted product. The plan
below is shaped around what makes the *repo* healthier — release
artifacts people can pull, polish that lands a first-time visitor,
self-host hardening, and contributor on-ramps. Hosted-product
scaffolding (signups, billing, pricing, marketing) is intentionally
out of scope.

---

## Where we are (2026-06-07)

- 290 backend tests pass; ruff clean; frontend typecheck + lint clean.
- Orchestrator + multi-provider routing + sandbox + smart retry are
  solid.
- Repo is **MIT-licensed** with full community files (SECURITY,
  CODE_OF_CONDUCT, CONTRIBUTING, CHANGELOG, issue/PR templates,
  CODEOWNERS, Dependabot, pre-commit) — see PR #2 (`oss-readiness`).
- GitHub App work (Phase 2) is **explicitly deferred** by the
  maintainer; greenfield + local-dir flows are the primary surface.

---

## Community-OSS phases

Four phases, ordered by what makes the repo more credible to a
first-time visitor and easier for self-hosters and contributors.
Hosted-product items have been dropped or recast.

### Phase 0 — Legal & community gate ✅

Completed in PR #2 (`oss-readiness`).

- **P0.1** MIT license at repo root + SPDX in `pyproject.toml`.
- **P0.2** `SECURITY.md` — private disclosure via GitHub Security
  Advisories.
- **P0.3** `CODE_OF_CONDUCT.md` — Contributor Covenant 2.1.
- **P0.4** `CONTRIBUTING.md` — dev env, commit conventions, agent
  schema gate, AI-PR policy.
- **P0.5** `CHANGELOG.md` — Keep-a-Changelog.
- **P0.6** `.github/` plumbing — issue templates, PR template,
  `CODEOWNERS`, Dependabot.
- **P0.7** README rewritten for strangers — value prop, screenshot
  slot, badges.

### Phase 1 — v0.1.0 release gate

The "tag a release and have people actually use it" layer. P1.10 is
the single highest-impact item: people want `docker pull` and a
GitHub Release, not "clone main and pray."

- **P1.1** ✅ Pre-commit config (ruff, file hygiene, detect-private-key).
  Closed in PR #2.
- **P1.2** ✅ Fail-loud on stub OAuth creds in `apps/web/auth.ts`.
  Closed in PR #2; smoke-tested with `next build`.
- **P1.3** Fail-loud on `AUTH_SECRET` placeholder in the backend.
  Same pattern as P1.2 — refuse to start in multi-tenant mode if the
  secret looks like the dev placeholder.
- **P1.4** ✅ Frontend typecheck baseline. Closed in PR #2; no drift.
- **P1.5** ✅ In-process token-bucket rate limiter at
  `apps/api/src/swarm_api/rate_limit.py`. Wired into
  `/jobs/from-prompt` (10/min per IP, burst 5) and `/github/webhook`
  (60/min per IP, burst 20). `/api/auth/swarm-token` is the
  frontend's responsibility. Set `SWARM_RATE_LIMIT_DISABLED=1` to
  bypass. 5 new tests.
- **P1.6** Background-task the synchronous `/repos/{id}/embed`
  endpoint so a thousand-chunk repo can't block the request loop for
  minutes. Real bug for any self-hoster running ingest.
- **P1.7** ~~Frontend route-gating middleware~~ → **Dropped.** Only
  mattered for multi-tenant signups; solo self-host doesn't need it.
- **P1.8** ✅ mypy baseline. Permissive starter config in
  `[tool.mypy]` (ignore_missing_imports, no required annotations);
  CI runs `uv run mypy` with `continue-on-error` so types are
  advisory until the existing 11 surface errors are cleaned up
  incrementally. 5 stale `# type: ignore` comments removed.
- **P1.9** ✅ `pytest-cov` configured for local runs. (Skipped the
  Codecov / hosted-badge route — passing CI is the quality signal,
  not a third-party dashboard.)
- **P1.10** **Release workflow.** On tag push: build + push
  `ghcr.io/aidancorrell/swarm-api:<tag>` and `swarm-web:<tag>`
  Docker images, create a GitHub Release with the CHANGELOG body.
  *The single highest-impact item for community OSS.*

### Phase 2 — GitHub App ⏸ Deferred

Greenfield + local-dir flows don't need any of this. Items kept in the
ROADMAP for the day the maintainer (or a contributor) revisits.

- **P2.1** Register the GitHub App.
- **P2.2** Installation-token PR flow (replace the legacy PAT path).
- **P2.3** `@swarm` mention → task retry, not fresh job spawn.
- **P2.4** "🤖 acknowledged" comment on `@swarm` mention.
- **P2.5** Spec/Plan/Execution tabs on `/app/jobs/[id]`.
- **P2.6** Check Runs wired into the orchestrator.

### Phase 3 — UX polish for a credible v1

What a first-time visitor sees when they actually launch the app.
Some items need visual eyes; called out where relevant.

- **P3.1** Toast + Skeleton primitive migration at five call sites
  (PromptForm, SpecEditor/PlanView, JobView, SettingsPanel,
  RegistryBrowser). Mechanical, visible quality win on every page.
- **P3.2** Drop legacy `SettingsPanel` dropdown — `/app/settings`
  covers everything now.
- **P3.3** Mobile + WCAG AA pass on Studio theme. (Needs visual eyes.)
- **P3.4** Hero screenshot + real logo + `/docs` route in Next.
  *Biggest first-impression lever.* Without it the README looks
  unfinished.
- **P3.5** Sweep absolute-pixel font sizes in older components.
- **P3.6** Replay / continue-from-here CTA on the job artifact page.

### Phase 4 — Self-hoster production trust

Make the Docker-compose deploy story credible without becoming a
hosting business. Helm chart for the k8s self-hoster crowd.

- **P4.1** ~~Backups (`pg_dump` cron)~~ → **Dropped.** Self-hosters
  own their backup story.
- **P4.2** ✅ Postgres + Redis images digest-pinned in
  `docker-compose.yml` (pinned 2026-06-07). Refresh procedure
  documented in the file header.
- **P4.3** Resource limits in compose (`cpus`, `mem_limit`) — defense
  against runaway agent loops.
- **P4.4** Sandbox in compose — service entry or build target so
  deployers don't have to remember `make sandbox`.
- **P4.5** ✅ Minimal Helm chart for k8s self-hosters at
  `helm/swarm/`. Postgres + Redis in-cluster by default; opt in to
  managed services via `postgres.enabled: false` +
  `externalDatabase.url`. `helm lint` clean. (Render/Fly templates
  dropped — those were hosted-product-shaped.)
- **P4.6** ✅ `docs/observability.md` covers structured logs,
  `/metrics`, `/health` vs `/ready`, the Sentry opt-in extra
  (`SENTRY_DSN`, `uv sync --extra sentry`), and an explicit
  "what we deliberately don't ship" section so self-hosters know
  swarm doesn't phone home.

### Phase 5 — ~~Go-to-market~~ Dropped

This is a community OSS project. No pricing, no billing, no docs site
behind a marketing funnel, no public demo SaaS, no VS Code extension
as a customer-acquisition channel. If those make sense someday a
contributor can revisit; not roadmap material today.

---

## Community-OSS additions (not in original roadmap)

Items that specifically make a community OSS project healthier. These
are higher-impact than another polish pass on the UI.

- **C1.** ✅ Example agent gallery in `packages/agents/community/`:
  `rust-coder`, `python-test-writer`, `docs-writer`. Each ships a
  full YAML + system prompt + validates via `swarm-agent validate`.
  Plus a `README.md` at `packages/agents/community/` explaining the
  structure for would-be contributors.
- **C2.** ✅ Contributor walkthroughs in `docs/`:
  - [`contributing-write-an-agent.md`](./docs/contributing-write-an-agent.md)
  - [`contributing-add-a-provider.md`](./docs/contributing-add-a-provider.md)
  - [`contributing-add-a-tool.md`](./docs/contributing-add-a-tool.md)
  CONTRIBUTING.md + README link to all three.
- **C3. `good first issue` triage pass.** Label 5–10 issues that
  match. Single biggest lever for first-time contributors.
- **C4. Bring `/docs` (P3.4) up first** as the contributor doc home,
  rather than a Mintlify-style marketing docs site. Markdown rendered
  in Next.

---

## Cut lines and order of attack

**Minimum viable cut for "v0.1.0 release" (~1 PR after the OSS-readiness one):**
P1.10 release workflow + P1.3 backend fail-loud + P1.6 embed
background task. Tag `v0.1.0` and people can `docker pull`.

**Then:** P3.4 hero screenshot (you, once you can see the UI) + P1.9
coverage + C1 example agents. That's the "looks like a real project"
gate.

**Then:** the rest of Phase 1, Phase 3, Phase 4 as time allows.
Phase 2 stays parked.

**Biggest risk:** none, really. Without hosted multi-tenant pressure,
nothing is on a clock.

**Biggest unlock:** P1.10. Without tagged Docker images people don't
deploy what you ship, and the "self-host" framing falls apart.

---

## Things only you can do (UI / external / decisions)

### Right after PR #2 merges — GitHub.com clicks

| What | Where | How |
|---|---|---|
| **Enable Discussions** | Repo Settings → Features → "Discussions" | The issue templates and CONTRIBUTING.md point users there. |
| **Protect `main`** | Settings → Branches → "Add rule" | Require PR review, require CI status checks (`python` and `web`). |
| **Add repo topics** | Repo home → ⚙ next to "About" | `ai-agents`, `agentic`, `llm`, `code-generation`, `self-hosted`, `fastapi`, `nextjs`. |
| **Decide repo rename** | Settings → top of page → "Rename" | `swarm-management` → `swarm` if you want it; update README clone URL + `registry_url` default in `apps/api/src/swarm_api/config.py` after. |

### To unlock P1.10 (release workflow)

| What | Where | How |
|---|---|---|
| **Enable GHCR for the repo** | Nothing to do, actually | GHCR images at `ghcr.io/<owner>/<image>` work out of the box for public repos; the workflow uses `GITHUB_TOKEN`. |
| **Tag a release** | Local | `git tag v0.1.0 && git push --tags`. The release workflow takes it from there. |

### Phase 3 polish that needs visual eyes (deferred to when you can verify locally)

| What | Why you |
|---|---|
| Hero screenshot for landing / README | Capture from `/app/jobs/<id>` mid-run on Studio theme; drop in `docs/assets/hero.png`. |
| Replace placeholder `★ swarm` wordmark with a real logo | Even a wordmark in a single weight is fine for v1. |
| Verify Toast/Skeleton migration didn't regress any page | Walk the five call sites in P3.1 after they land. |
| WCAG AA contrast spot check on all 8 themes | Tokyo and Terminal are the at-risk ones. |

---

## Historical: closed-out follow-ups

The old `A1.3-followup-N`, `B*-followup-N`, etc. ids stay valid for
grepping commit messages. Mapping for active ones:

- A1.3-followup-3 (rate limit `/api/auth/swarm-token`) → **P1.5**
- A1.3-followup-7 (frontend pnpm broken) → ✅ Closed in PR #2 (P1.4).
- A1.3-followup-8 (route gating) → **Dropped** (was P1.7).
- B1-followup-1 (register GitHub App) → **P2.1** (deferred).
- B3-followup (installation-token PR flow) → **P2.2** (deferred).
- B4-spawn-followup-1 (PR-review-comment → retry) → **P2.3** (deferred).
- B4-spawn-followup-2 (persist spec/plan) → done; UI lift is **P2.5**.
- B4-spawn-followup-3 (per-installation rate limit) → **P1.5**.
- B4-spawn-followup-4 ("🤖 acknowledged" comment) → **P2.4** (deferred).
- B5-followup (Check Runs) → **P2.6** (deferred).
- D2-followup (landing polish) → **P3.4**.
- D3-followup (Toast/Skeleton) → **P3.1**.
- D4-followup (font sizes) → **P3.5**.
- D5-followup (drop SettingsPanel) → **P3.2**.
- D6-followup (job artifact polish) → **P3.6** (replay CTA);
  Spec/Plan tabs deferred with **P2.5**.
- E1-followup (compose hardening) → **P4.2** + **P4.3** + **P4.4**.
- C1-followup (drop `semantic=true` flag) → low-priority follow-up,
  not phased.
