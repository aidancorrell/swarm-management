# swarm (working title: swarm management)

An open-source, self-hostable platform that orchestrates specialized AI agents
to autonomously build software from a structured prompt. See
[`PROJECT_PLAN.md`](./PROJECT_PLAN.md) for the full design.

> **Status:** Phase 0 **complete**, Phase 1 **stage A** (planning) in.
> Three-step UI flow: prompt → `architect` spec (editable) → approve →
> `planner` task DAG (validated, grouped by execution wave). Execution
> (Celery + Docker sandbox + the rest of the agent roster) is the next
> stage.

## Requirements

- Docker + docker-compose (for the all-in-one path)
- Or, for local dev without Docker:
  - Python 3.12 + [`uv`](https://docs.astral.sh/uv/) ≥ 0.5
  - Node.js ≥ 20 + `pnpm` ≥ 9

## Quick start (Docker)

```bash
git clone <this-repo> swarm
cd swarm
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY
docker-compose up --build
```

Then open:

- Web UI: <http://localhost:3000>
- API:    <http://localhost:8000/health>

## Local dev (no Docker)

In one terminal — API:

```bash
cp .env.example .env  # edit ANTHROPIC_API_KEY
uv sync --extra dev
uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000
```

In another — web:

```bash
pnpm install
pnpm --filter @swarm/web dev
```

## Layout

```
apps/
  api/          # FastAPI backend
  web/          # Next.js 14 frontend
packages/
  core/         # swarm-core: providers, agent schema, loader, registry
  agents/       # YAML agent definitions (built-in roster)
docker/         # Sandbox + db init scripts
docker-compose.yml
PROJECT_PLAN.md # source of truth for design + phasing
```

## Tests

```bash
uv run pytest            # all Python tests
pnpm -r test             # all JS/TS tests (when present)
```

## Phase 0 status — complete

| Deliverable | Status |
| --- | --- |
| 1. Monorepo scaffold (pnpm + uv) | ✅ |
| 2. docker-compose (postgres + pgvector, redis, api, web) | ✅ |
| 3. FastAPI `/health` + structured logging | ✅ |
| 4. Next.js prompt → response page wired to API | ✅ |
| 5. Anthropic provider with streaming `complete()` | ✅ |
| 6. Agent schema + YAML loader | ✅ (locked) |
| 7. `architect` built-in agent | ✅ |
| 8. Web UI → `/agents/architect/run` streaming (markdown) | ✅ |

## Phase 1 status

| Deliverable | Status |
| --- | --- |
| 1. Spec editor in web UI (markdown + live preview + approve) | ✅ |
| 2. `planner` agent (spec → JSON task DAG) | ✅ |
| 3. Plan view in UI (waves, agent assignments) | ✅ (text-based; force-graph is Phase 2) |
| 4. Docker sandbox runner | ⏭ |
| 5. Celery task execution (parallel, DAG-respecting) | ⏭ |
| 6. WebSocket progress streaming | ⏭ |
| 7. `scaffolder` / `backend-coder` / `frontend-coder` / `tester` / `reviewer` agents | ⏭ |
| 8. Validation: run tests in sandbox | ⏭ |
| 9. Output: zip + `PROJECT_GUIDE.md` | ⏭ |
| 10. Read-only spidergraph viz on job page | ⏭ |
| 9. `.env.example` | ✅ |
| 10. Setup README | ✅ |

## License

TBD — see PROJECT_PLAN.md ("Open questions").
