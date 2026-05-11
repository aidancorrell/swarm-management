# swarm agents

Built-in agent definitions live in `builtin/`. Each agent is a single YAML
file conforming to the schema in `packages/core/src/swarm_core/agents/schema.py`
(see also `PROJECT_PLAN.md` → "THE AGENT DEFINITION SCHEMA").

Prompts referenced from an agent YAML are resolved relative to that YAML's
directory. Convention: keep prompt markdown files in a sibling `prompts/`
folder.

## Layout

```
packages/agents/
├── builtin/
│   ├── architect.yaml             # (added after the schema review gate)
│   └── prompts/
│       └── architect.system.md
└── README.md
```

## Adding a new built-in agent

1. Create `builtin/<id>.yaml`.
2. Put the system prompt at `builtin/prompts/<id>.system.md`.
3. Validate locally:

   ```bash
   uv run python -c "from pathlib import Path; from swarm_core.agents import load_agents_dir; print(load_agents_dir(Path('packages/agents/builtin')).list())"
   ```

The API loads this directory at startup and refuses to start if any
definition is invalid.
