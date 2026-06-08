# swarm

> Open-source, self-hostable platform that orchestrates specialised AI
> agents to build software from a prompt — greenfield projects from a
> blank workspace, or feature work on an existing repo.

[![CI](https://github.com/aidancorrell/swarm-management/actions/workflows/ci.yml/badge.svg)](https://github.com/aidancorrell/swarm-management/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Code of Conduct](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](./CODE_OF_CONDUCT.md)

<!--
TODO(P3.4): add a hero screenshot or short demo loop here.
Capture from /app/jobs/<id> mid-run on the Studio theme and commit to
docs/assets/hero.png.
-->

```text
prompt → architect → planner → orchestrator → (scaffolder, implementers, tester, reviewer)
                                                     │
                                                     ▼
                                             files on your disk
                                                  or a PR
```

## What it does

You give swarm a prompt — *"build a Postgres-backed Slack reminder
bot"*, or *"add OAuth login to this repo"*. A small graph of
specialised agents (architect, planner, scaffolder, two
implementers, tester, reviewer) coordinate to:

1. Plan the work as a DAG.
2. Write the code into a workspace on disk (greenfield) or a branch on
   your repo (existing project).
3. Run tests, surface failures, and either retry or open a PR for you
   to review.

You watch it work over an SSE stream. When it's done you get either a
folder of files on your machine or a pull request.

## Why this one

- **Self-hosted by default.** Your code, your provider keys, your
  Postgres. Docker Compose for production-ish; SQLite for five-minute
  local dev.
- **Greenfield is first-class.** Most agentic tools assume an existing
  repo. swarm scaffolds from zero into a target directory you choose.
- **Multi-provider.** Anthropic, OpenAI, Gemini, Ollama — pick a
  different model per agent if you want (cheap planner, expensive
  implementer).
- **Sandboxed execution.** Tool calls run inside a `--network none`
  Docker container by default; `direct` mode for trusted local dev.
- **Agent definitions are YAML.** Easy to fork the built-ins or write
  community agents.

## Quick start (5 minutes)

```bash
git clone https://github.com/aidancorrell/swarm-management.git
cd swarm-management

# Python workspace
uv sync --all-packages --all-extras

# Frontend (skip if you only want the CLI)
pnpm install

cp .env.example .env   # set ANTHROPIC_API_KEY at minimum
```

In two terminals:

```bash
# Terminal 1 — backend (SQLite, no Postgres needed for dev)
DATABASE_URL="sqlite+aiosqlite:///$(pwd)/local-swarm.db" \
JOBS_DIR=/tmp/swarm-jobs-local \
  uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000

# Terminal 2 — frontend
pnpm --filter @swarm/web dev
```

Then open <http://localhost:3000>.

Or, headless from the CLI:

```bash
uv run swarm scaffold "build a CLI fortune cookie program" --to ~/scratch/fortune
```

Full setup walkthrough lives in [`docs/quickstart.md`](./docs/quickstart.md).

## Docker (production-ish)

```bash
cp .env.example .env   # set ANTHROPIC_API_KEY
make up                # postgres + redis + api + web, with healthchecks
make migrate           # apply Alembic migrations
```

See [`compose.override.yml.example`](./compose.override.yml.example)
for a dev-mode overlay with hot reload.

## Kubernetes

A minimal Helm chart lives at [`helm/swarm/`](./helm/swarm/):

```bash
helm install swarm ./helm/swarm \
  --create-namespace --namespace swarm \
  --set api.secrets.ANTHROPIC_API_KEY=sk-ant-...
```

In-cluster Postgres + Redis by default; opt in to managed services
via `externalDatabase.url` / `externalRedis.url`. See
[`helm/swarm/README.md`](./helm/swarm/README.md).

## How it works

| Component | What |
|---|---|
| **Architect** | Reads the prompt, drafts a one-page spec. |
| **Planner** | Turns the spec into a typed DAG of tasks with dependencies. |
| **Orchestrator** | Executes the DAG wave-by-wave; honours `max_concurrency`, retries, per-agent model overrides. |
| **Implementers** | `scaffolder`, `backend-coder`, `frontend-coder` — write files into a sandboxed workspace. |
| **Tester** | Runs the project's test suite and reports back. |
| **Reviewer** | Reads the diff, calls out issues. |

Deeper tour in [`docs/architecture.md`](./docs/architecture.md).

## Layout

```
apps/
  api/             # FastAPI backend (swarm_api)
  web/             # Next.js 14 App Router (@swarm/web)
packages/
  core/            # Runtime, orchestrator, providers, tools, ingestion
  agents/          # YAML agent definitions (builtin/ + community/)
  sdk/             # swarm-agent CLI (author/validate community agents)
  cli/             # swarm CLI (scaffold/agents/jobs/registry client)
docs/              # User-facing docs
docker/            # Sandbox runner + Postgres init
```

## Status

Pre-1.0. The orchestrator, multi-provider routing, sandbox, embeddings,
and core CLI are stable. Hosted multi-tenant features (GitHub App PR
flow, `@swarm` mention dispatch, real rate limits, billing) are works
in progress — see [`ROADMAP.md`](./ROADMAP.md) for the phased plan and
[`CHANGELOG.md`](./CHANGELOG.md) for what shipped.

## Documentation

| Doc | What |
|---|---|
| [`docs/quickstart.md`](./docs/quickstart.md) | Clone to working in 5 minutes |
| [`docs/architecture.md`](./docs/architecture.md) | How a prompt becomes code |
| [`docs/cli.md`](./docs/cli.md) | `swarm` CLI reference |
| [`docs/observability.md`](./docs/observability.md) | Structured logs, `/metrics`, Sentry (opt-in) |
| [`docs/github-app-setup.md`](./docs/github-app-setup.md) | Register the GitHub App for PR + `@swarm` flows |
| [`ROADMAP.md`](./ROADMAP.md) | What's next, phase-by-phase |
| [`CONTRIBUTING.md`](./CONTRIBUTING.md) | How to help |
| [`docs/contributing-write-an-agent.md`](./docs/contributing-write-an-agent.md) | Walkthrough: writing a custom agent |
| [`docs/contributing-add-a-provider.md`](./docs/contributing-add-a-provider.md) | Walkthrough: adding a new LLM provider |
| [`docs/contributing-add-a-tool.md`](./docs/contributing-add-a-tool.md) | Walkthrough: adding a new tool |
| [`SECURITY.md`](./SECURITY.md) | Reporting vulnerabilities |
| [`CHANGELOG.md`](./CHANGELOG.md) | Notable changes |

## Contributing

We'd love help. Concrete starting points and dev-environment notes are
in [`CONTRIBUTING.md`](./CONTRIBUTING.md). All participation is
governed by the [Code of Conduct](./CODE_OF_CONDUCT.md).

Found a security issue? Please use private disclosure — see
[`SECURITY.md`](./SECURITY.md).

## License

[MIT](./LICENSE).
