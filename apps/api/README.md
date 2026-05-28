# swarm-api

FastAPI backend for the swarm management platform.

## Local dev

From the repo root:

```bash
uv sync
uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000
```

Then hit:
- `GET http://localhost:8000/health` — liveness
- `GET http://localhost:8000/agents` — list loaded agent definitions
- `GET http://localhost:8000/agents/{id}` — fetch a single agent definition
- `POST http://localhost:8000/agents/{id}/run` — stream a run of the agent
  (requires `ANTHROPIC_API_KEY`); request body `{"prompt": "...", "max_tokens": 8192}`
- `POST http://localhost:8000/plans/validate` — validate raw planner JSON;
  body `{"dag": {...}, "spec": "...", "planner_model": "..."}`; returns a
  `Plan` (DAG + metadata) plus topological waves and unknown-agent flags
- `POST http://localhost:8000/jobs/run` — execute a validated `Plan`
  synchronously; body `{"plan": {...}, "spec": "..."}`; returns the final
  `JobRun` (per-task status, outputs, tool call records). Each job gets a
  workspace at `$JOBS_DIR/<plan_id>/`.

## Database migrations

Alembic manages the schema on Postgres. Run pending migrations before
serving:

```bash
make migrate                                  # alembic upgrade head
make migrate-revision name="add users table"  # autogenerate a new revision
make migrate-down                             # roll back one revision
```

SQLite (used by tests and quick-start) skips Alembic and uses
`Base.metadata.create_all` directly — Alembic's ALTER support on SQLite
is too limited to be worth the cost. The split is enforced at startup
by `apps/api/src/swarm_api/main.py`.

## Tests

```bash
uv run pytest apps/api/tests
```
