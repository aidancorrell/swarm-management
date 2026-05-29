# CLI reference

`swarm` is the power-user CLI for the platform. Installed by `uv sync`
in the workspace; invoke with `uv run swarm …` or by activating the
venv directly.

## Global options

```
swarm [--api-url URL] <command> …
```

`--api-url` defaults to `http://localhost:8000`. Set `SWARM_API_URL`
in the environment to override globally.

## Commands

### `swarm scaffold "<prompt>" --to <path>`

End-to-end greenfield run: prompt → architect → planner → orchestrator
→ files written to `<path>`. Useful when you want to stay in the
terminal instead of clicking through the web flow.

```bash
swarm scaffold "A Python CLI that converts CSV files to Markdown tables" \
  --to ~/projects/csv2md
```

What happens under the hood:

1. POSTs to `/jobs/from-prompt` with `target_dir=<path>`.
2. Polls `/jobs` until the auto-pipeline registers a new entry.
3. Polls `/jobs/<id>` every 2s (override with `--poll-interval`) until
   the status reaches a terminal state.
4. On success, prints the top-level entries that landed so you can
   `cd` in.
5. Exit code: `0` for completed, `2` for failed, `1` for transport
   errors.

The `<path>` can use `~` — tilde expansion happens server-side.

### `swarm agents list`

List every agent loaded in the running API.

```
$ swarm agents list
Agents
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┓
┃ ID             ┃ Name           ┃ Cost Tier ┃ Tags       ┃ Model              ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━┩
│ architect      │ Architect      │ premium   │ planning   │ claude-opus-4-7    │
│ planner        │ Planner        │ standard  │ planning   │ claude-sonnet-4-6  │
│ scaffolder     │ Scaffolder     │ standard  │ build      │ claude-sonnet-4-6  │
│ backend-coder  │ Backend Coder  │ standard  │ build      │ claude-sonnet-4-6  │
│ frontend-coder │ Frontend Coder │ standard  │ build      │ claude-sonnet-4-6  │
│ tester         │ Tester         │ cheap     │ verify     │ claude-haiku-4-5   │
│ reviewer       │ Reviewer       │ standard  │ verify     │ claude-sonnet-4-6  │
└────────────────┴────────────────┴───────────┴────────────┴────────────────────┘
```

### `swarm agents install <agent_id>`

Pull an agent from the community registry. The registry URL is the
one configured on the API (`REGISTRY_URL`).

### `swarm jobs list`

Show the 20 most-recent jobs in the active workspace.

### `swarm jobs status <job_id>`

Detail view for one job — status, started/finished timestamps, error
if any, and a per-task table.

### `swarm run "<prompt>" [--agent <id>]`

Stream a single agent's response without going through the full
architect → planner → execute pipeline. Default agent is `architect`,
so this is the "give me a spec for X" shortcut.

### `swarm registry list`

Browse the community agent registry without going through the web UI.

## Exit codes

- `0` — success
- `1` — transport error (couldn't reach API) or invalid invocation
- `2` — job ended in `failed` or `cancelled`

## Env vars

- `SWARM_API_URL` — default API base URL (overridden by `--api-url`)

The CLI does not yet read `API_KEY` or an Auth.js token. If your API
is in multi-tenant mode (AUTH_SECRET set), the CLI will get 401s.
Tracked as a follow-up.

## Not yet covered

- Workspace switching (today: whatever the API resolves)
- Secrets management (today: only via the web `/app/settings`)
- Sign-in (today: solo-mode only)

These will land alongside the broader auth follow-ups in ROADMAP.
