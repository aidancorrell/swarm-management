# ROADMAP

Path from late-stage MVP to viable, marketable product. Companion to
`PROJECT_PLAN.md` (which owns phases 0–5, already complete) — this doc
owns the post-MVP product roadmap.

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
