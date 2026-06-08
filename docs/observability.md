# Observability

How to see what swarm is doing in production. Everything here is
opt-in — solo self-hosters running for personal use can skip the
whole doc.

## Structured logs

Every request emits structured JSON logs by default. Toggle with
`LOG_JSON=false` for human-readable lines during local dev.

```
{"event":"http.request","method":"POST","path":"/jobs","request_id":"…",
 "user_id":"solo-user","workspace_id":"solo-default","duration_ms":423,
 "status_code":201}
```

The `request_id` propagates through every log line emitted while
handling that request — grep for it across services to reconstruct
a flow. The HTTP response also carries it as the `X-Request-ID`
header so clients can quote it back in bug reports.

## /metrics (Prometheus)

`GET /metrics` returns Prometheus text format. Scrape it from your
Prometheus / Grafana Agent / VictoriaMetrics setup. Counters:

| Metric | Labels | Meaning |
|---|---|---|
| `swarm_requests_total` | `method`, `path`, `status` | All HTTP requests. |
| `swarm_requests_errors_total` | `method`, `path` | 5xx responses only. |
| `swarm_jobs_started_total` | — | Jobs that entered the orchestrator. |
| `swarm_jobs_completed_total` | — | Jobs that reached `COMPLETED`. |
| `swarm_jobs_failed_total` | — | Jobs that reached `FAILED`. |
| `swarm_jobs_completed_duration_seconds_sum` | — | Wall-clock spent on successful jobs (divide by `_completed_total` for avg). |
| `swarm_jobs_failed_duration_seconds_sum` | — | Same, for failed jobs. |
| `swarm_agent_invocations_total` | `agent_id` | Per-agent dispatch count. Useful for spotting an agent that's looping. |

Health endpoints are separate from `/metrics`:

- `GET /health` — cheap liveness check, no I/O. Use this for compose
  / k8s liveness probes.
- `GET /ready` — readiness check; probes the database. Returns 503
  with per-component status when something's sick. Use this for
  readiness probes.

## Sentry (optional)

Sentry catches exceptions you wouldn't otherwise notice — agent
runtime errors, provider 5xx storms, the occasional database hiccup.
It's not bundled by default because it's a third-party service and
many self-hosters don't want one. Wire it in three steps:

### 1. Install the `sentry` extra

```bash
uv sync --all-packages --extra sentry
```

Or, if you're building Docker images yourself, add `sentry-sdk[fastapi]`
to the relevant deps. The bundled `swarm-api` Docker image ships
without it.

### 2. Set the DSN

```
SENTRY_DSN=https://<your-key>@<your-org>.ingest.sentry.io/<project-id>
SENTRY_ENVIRONMENT=production
```

The DSN comes from your Sentry project's settings (Settings → Client
Keys). `SENTRY_ENVIRONMENT` defaults to `production`; set it to
`staging` / `dev` / your own value to slice errors per deployment.

### 3. Restart the API

```bash
make down && make up
# or
uv run --package swarm-api uvicorn swarm_api.main:app --reload --port 8000
```

You should see one log line at startup:

```json
{"event":"sentry.enabled","environment":"production","level":"info"}
```

If `SENTRY_DSN` is unset, the `init_sentry` call no-ops. If the DSN is
set but the `sentry` extra isn't installed, init silently fails — the
app still runs.

### What's reported

- Unhandled exceptions in routes, middlewares, and background tasks.
- `traces_sample_rate=0.0` by default — performance traces are off
  unless you patch `init_sentry` in `observability.py`. (We default
  off to keep cost predictable; flip on if you want.)
- `send_default_pii=False` — Sentry won't capture request bodies,
  headers, or cookies. Prompts and provider responses stay out of
  your Sentry org.

## What we deliberately don't ship

- **No hosted dashboard** — swarm is the OSS project; there's no
  `app.swarm.dev` SaaS. Self-hosters point their own
  Prometheus/Grafana/Sentry at the endpoints above.
- **No telemetry phone-home** — the project does not call out to
  anyone at runtime. Anything that talks to an LLM provider is doing
  it because *you* asked it to. Logs stay on your host until you
  ship them somewhere.
- **No bundled exception reporter** — the `sentry-sdk[fastapi]`
  dependency is an opt-in extra (`uv sync --extra sentry`); the
  default install doesn't fetch it.
