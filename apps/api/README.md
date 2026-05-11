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
- `POST http://localhost:8000/complete` — streaming completion (requires `ANTHROPIC_API_KEY`)

## Tests

```bash
uv run pytest apps/api/tests
```
