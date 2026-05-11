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
  returns the parsed tasks, topological waves, and any tasks whose
  `agent_id` is not in the loaded registry

## Tests

```bash
uv run pytest apps/api/tests
```
