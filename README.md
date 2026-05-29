# swarm

> Open-source, self-hostable platform that orchestrates specialised AI
> agents to build software from a prompt. Greenfield projects from a
> blank workspace, or feature work on an existing local repo. PR
> opening is optional (works with a GitHub PAT or a GitHub App when
> configured).

```
prompt → architect → planner → orchestrator → (scaffolder, implementers, tester, reviewer)
                                                      │
                                                      ▼
                                              files on your disk
                                              or PR on your repo
```

## Status (2026-05-29)

Phases 0–5 of the original plan are complete. Phase A foundations
(Alembic migrations, synchronous job persistence, observability,
workspace TTL, multi-tenant schema, JWT auth, per-workspace
secrets) and large swaths of Phase B (GitHub App primitives, webhook
dispatch, `@swarm` mention pipeline) and Phase C (real
`text-embedding-3-small` cosine search, auto-embed at ingest, large-
repo posture) are also in. See [`ROADMAP.md`](./ROADMAP.md) for the
honest assessment and the punch list of what's still stubbed.

7 built-in agents in `packages/agents/builtin/`: architect, planner,
scaffolder, backend-coder, frontend-coder, tester, reviewer.

Providers wired: Anthropic, OpenAI, Google Gemini, Ollama (per-agent
selection, with smart retry/backoff for rate limits).

## Get started

5-minute walkthrough is in [`docs/quickstart.md`](./docs/quickstart.md).
The TL;DR:

```bash
git clone https://github.com/aidancorrell/swarm-management.git
cd swarm-management
uv sync --all-packages --all-extras
pnpm install
cp .env.example .env  # set ANTHROPIC_API_KEY

# In two terminals:
DATABASE_URL="sqlite+aiosqlite:///$(pwd)/local-swarm.db" \
JOBS_DIR=/tmp/swarm-jobs-local \
  uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000

pnpm --filter @swarm/web dev
```

Then open http://localhost:3000.

## Documentation

| Doc | What |
|---|---|
| [`docs/quickstart.md`](./docs/quickstart.md) | Clone to working in 5 minutes |
| [`docs/architecture.md`](./docs/architecture.md) | How a prompt becomes code |
| [`docs/cli.md`](./docs/cli.md) | `swarm` CLI reference |
| [`docs/github-app-setup.md`](./docs/github-app-setup.md) | Register the GitHub App for PR + `@swarm` flows |
| [`ROADMAP.md`](./ROADMAP.md) | Honest assessment + remaining work, plus every active follow-up |
| [`CLAUDE.md`](./CLAUDE.md) | Project conventions + non-obvious quirks |
| [`PROJECT_PLAN.md`](./PROJECT_PLAN.md) | Original phase design (historical) |

## Layout

```
apps/
  api/         # FastAPI backend (swarm_api)
  web/         # Next.js 14 App Router (@swarm/web)
packages/
  core/        # swarm_core: runtime, orchestrator, providers, tools, ingestion
  agents/      # YAML agent definitions (builtin/ + community/)
  sdk/         # swarm-agent CLI (author/validate community agents)
  cli/         # swarm CLI (scaffold/agents/jobs/registry client)
docs/          # User-facing docs
docker/        # Sandbox runner + Postgres init
ROADMAP.md     # Path from MVP to viable product (current source of truth for prioritisation)
PROJECT_PLAN.md  # Original phase plan (historical reference)
CLAUDE.md      # Project conventions
```

## Two flavours of running it

### Local dev (recommended for self-host)

See `docs/quickstart.md`. SQLite file-backed, no Docker required.

### Docker (production-ish)

```bash
cp .env.example .env  # set ANTHROPIC_API_KEY
make up
```

Includes Postgres (pgvector), Redis, the API, and the web UI. Every
service has a healthcheck; `make migrate` applies Alembic. See
`docker-compose.yml` for the env passthrough surface and
`compose.override.yml.example` for dev-time hot-reload.

## Tests

```bash
uv run pytest             # all Python tests (250+ passing)
uv run ruff check .       # lint
pnpm --filter @swarm/web typecheck
```

CI runs all three on every push — see `.github/workflows/ci.yml`.

## License

TBD — tracked in PROJECT_PLAN.md "Open questions".
