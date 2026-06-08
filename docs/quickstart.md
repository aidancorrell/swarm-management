# Quickstart — self-host

Get the swarm stack running locally in about five minutes. Solo-mode
(no auth, single user, file-backed SQLite or Postgres). Greenfield-only
or local-repo-only flow — no GitHub App required.

## What you need

- macOS or Linux
- Python 3.12 (we use [uv](https://docs.astral.sh/uv/) — install with
  `curl -LsSf https://astral.sh/uv/install.sh | sh` if you don't have it)
- Node 20+ (any version that ships a working `pnpm` via corepack — Node
  23 has a corepack signing-key bug; use Node 20 or install pnpm
  standalone with `brew install pnpm`)
- An Anthropic API key (you can swap in OpenAI / Gemini / Ollama later)

## 1. Clone + install

```bash
git clone https://github.com/aidancorrell/swarm-management.git
cd swarm-management

# Python workspace
uv sync --all-packages --all-extras

# JS workspace
pnpm install
```

## 2. Configure the bare minimum

```bash
cp .env.example .env
# Edit .env and set:
#   ANTHROPIC_API_KEY=sk-ant-...
```

Everything else can stay at defaults for local solo-mode. The full env
matrix is documented in `.env.example` itself; you only need the
Anthropic key to do useful work.

## 3. Run the API and web

In one terminal:

```bash
# Use a file-backed SQLite so jobs survive across restarts without
# needing docker-compose / Postgres for the quickstart.
DATABASE_URL="sqlite+aiosqlite:///$(pwd)/local-swarm.db" \
JOBS_DIR=/tmp/swarm-jobs-local \
  uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000
```

In another:

```bash
pnpm --filter @swarm/web dev
```

Open:

- http://localhost:3000 — marketing landing page
- http://localhost:3000/app — the interactive app
- http://localhost:3000/app/settings — workspace, secrets, GitHub
  (greyed out in solo mode), theme picker
- http://localhost:8000/docs — FastAPI auto-docs

## 4. Run your first job

Two flavours, pick one:

### Option A — Greenfield from the CLI

```bash
uv run swarm scaffold "A Python CLI that converts CSV files to Markdown tables" \
  --to ~/scratch/csv2md
```

This posts to `/jobs/from-prompt` with `target_dir` set, polls until
terminal, and writes the project under `~/scratch/csv2md`.

When it finishes you'll see a list of the top-level entries that
landed. `cd` into the directory and you're done — no zip download
required.

### Option B — Greenfield from the web

1. Open http://localhost:3000/app
2. Type a prompt in the textarea (or click one of the sample chips)
3. Skip the "Repo context" section — leave it on **None (Greenfield)**
4. Click **▶ GENERATE SPEC**, watch the architect stream the spec
5. Click **APPROVE SPEC** to move to the plan stage
6. After the planner finishes, you'll see a green **GREENFIELD** badge
   and a **TARGET DIRECTORY** input. Leave empty (scratch under
   `$JOBS_DIR`) or set an absolute path.
7. Click **▶ EXECUTE** and watch the agents run
8. When complete, the workspace path appears prominently at the top of
   `/app/jobs/<id>` — click "Copy path" or open the directory directly

### Option C — Existing local repo

1. Open http://localhost:3000/app
2. In the "Repo context" panel, paste an absolute path to a repo on
   your machine (e.g. `~/code/my-project`) and click **INGEST**
3. Wait for the status to flip to **READY**
4. Select the repo from the list, then type a prompt about it
5. The rest is the same — the orchestrator runs and writes changes
   into a scratch workspace under `$JOBS_DIR` so your original repo
   isn't touched directly

## 5. Where do the files actually go?

For **greenfield with `target_dir` set** — exactly where you told it.

For **greenfield without `target_dir`** — `$JOBS_DIR/<job_id>` (default
`/tmp/swarm-jobs/<job_id>`).

For **existing-repo runs** — a scratch copy under
`$JOBS_DIR/<job_id>`; your input repo is read-only from swarm's POV.

The `/app/jobs/<id>` artifact page shows the absolute path at the top.

## 6. What's the difference between solo mode and multi-tenant?

| | Solo mode | Multi-tenant |
|---|---|---|
| `AUTH_SECRET` | unset | set (e.g. `openssl rand -base64 48`) |
| Sign-in | not required | GitHub OAuth via `/sign-in` |
| Users | 1 (synthetic "solo-user") | real, scoped per `users` table |
| Workspaces | 1 (`solo-default`) | one per personal org + N for shared orgs |
| Secrets endpoint | global (single user owns everything) | per-workspace |
| Best for | self-host, single dev | hosted, teams |

You can flip between them by setting / unsetting `AUTH_SECRET` and
restarting the API. The schema stays the same; new tenants are
auto-provisioned on first sign-in.

## 7. Common follow-ups

- **Persist jobs across restarts with Postgres**: see
  `docker-compose.yml` and run `make up`. Migrations apply
  automatically via `make migrate` (or set `DATABASE_URL` to your
  Postgres and run `cd apps/api && uv run --package swarm-api alembic upgrade head`).
- **Connect a GitHub App for PR opening + `@swarm` mentions**: see
  [`docs/github-app-setup.md`](./github-app-setup.md).
- **Use OpenAI for embeddings (semantic repo search)**: set
  `OPENAI_API_KEY` and pass `embed=true` when ingesting a repo, or
  hit `POST /repos/<id>/embed` to backfill.
- **Lock down where greenfield can write** (multi-tenant): set
  `SWARM_TARGET_DIR_ROOTS=/path/a:/path/b` to restrict the writeable
  surface.
- **Hook up Sentry + Prometheus**: see
  [`docs/observability.md`](./observability.md). Both are opt-in;
  swarm doesn't phone home or ship a hosted dashboard.

## Troubleshooting

- **`Cannot connect to API at http://localhost:8000`** — make sure
  uvicorn is running and listening on 8000 (`curl localhost:8000/health`
  should return `{"status":"ok"}`).
- **Frontend shows a blank page** — check `pnpm` actually installed
  deps. On Node 23, corepack may be broken; downgrade to Node 20 or
  install pnpm standalone (`brew install pnpm`).
- **"pgvector extension not found"** — only matters with Postgres. The
  pg image we use (`pgvector/pgvector:pg16`) has it pre-installed.
  Self-installed Postgres needs `CREATE EXTENSION vector;` once.
- **Architect / planner times out** — likely a rate-limit. The smart
  retry helper in `agent_runtime.py` honors `retry-after`. Watch the
  log line `agent.create.retry` for the backoff schedule.
