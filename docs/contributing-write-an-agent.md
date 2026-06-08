# Writing a custom agent

How to add a specialist agent to swarm — either a builtin (lives in
`packages/agents/builtin/`, ships with the project) or a community
agent (lives in `packages/agents/community/`, opt-in).

The bar for builtin is higher: it's part of the supported product
surface, the planner reaches for it by default, and the agent schema
gate (see CLAUDE.md) applies. Community agents are friendlier — the
review is mostly "does this YAML validate and does the prompt look
sensible."

## What an agent is, mechanically

A YAML file plus a system-prompt markdown file. The orchestrator's
planner reads the YAML's `abilities` matrix to decide which agent to
dispatch for each task in the DAG. At dispatch time the runtime
loads the system prompt, drops in the task description + workspace
context, and streams tokens from the chosen provider.

That's the whole stack. There's no code to write for a new agent;
the YAML + prompt are the agent.

## 1. Scaffold

```bash
uv run swarm-agent new --name my-rust-coder --community
```

This creates:

```
packages/agents/community/my-rust-coder/
  my-rust-coder.yaml
  prompts/
    my-rust-coder.system.md
```

For builtin (admin-only):

```bash
uv run swarm-agent new --name my-agent --builtin
```

## 2. Fill out the YAML

The schema lives in
`packages/core/src/swarm_core/agents/schema.py` and is locked
(see CLAUDE.md Phase 0 review gate). Reach for an existing community
agent as your starting point. The fields you'll actually edit:

```yaml
id: my-rust-coder
name: My Rust Coder
version: 0.1.0
description: One-sentence honest description of what this agent is for.

abilities:
  languages: {rust: 95, python: 30}      # 0–100, calibrate against builtins
  domains: {api_design: 70, ui: 5}        # see schema.py for the full list
  task_types: {implementation: 90, ...}   # implementation/refactor/...

model:
  preferred: claude-sonnet-4-6            # or gpt-4o, gemini-2.0-flash, etc.
  provider: anthropic                     # must match a registered provider
  fallback: [claude-opus-4-7]             # if preferred 5xxs persistently
  temperature: 0.3                        # OMIT for claude-opus-4-7 — rejects it

max_iterations: 15                        # tool-call loop cap
context_window_target: 80000              # planner uses this to chunk work
cost_tier: standard                       # cheap | standard | expensive

tags: [rust, backend, cli]                # for registry filtering

tools:                                    # which tools the runtime exposes
  - read_file
  - write_file
  - list_files
  - execute_shell
  - code_search

system_prompt_path: ./prompts/my-rust-coder.system.md
output_schema: code_changes               # see schema.py for available schemas
```

### Calibrating the abilities matrix

Open `packages/agents/builtin/backend-coder.yaml` and use it as your
scale. backend-coder rates `python: 95` and `ui: 10`. That's the
range. A score of:

- **90+** → "This is the agent's bread and butter."
- **70–89** → "Strong; the planner should prefer this for borderline
  cases."
- **40–69** → "Competent; will succeed but isn't a specialist."
- **0–39** → "Avoid sending this kind of work here."

Be honest. Over-rating an agent just gets it dispatched for things it
fumbles, and the orchestrator's retry-with-context costs real tokens
when that happens.

## 3. Write the system prompt

The prompt lives in `prompts/<id>.system.md`. It's plain markdown;
the runtime drops it in at the top of the messages list. Look at the
community examples (`docs-writer.system.md` is the shortest) for a
template.

Things the runtime substitutes at dispatch:

- `{{workspace}}` — absolute path to the job's workspace directory.

That's it. Don't expect other substitutions; the rest of the context
comes through the messages list.

Style:

- **Lead with role.** First sentence: "You are the …". Don't bury it.
- **Be specific about style + conventions.** "Use `tokio` unless the
  project already pins `async-std`" beats "use idiomatic Rust."
- **Be explicit about what you don't do.** A "You do not introduce
  new dependencies without justification" section saves the reviewer
  a round trip.
- **End with the output contract.** Remind the agent what schema to
  return.

The implementer prompts in `packages/agents/builtin/prompts/` are
the reference. Match their voice.

## 4. Validate

```bash
uv run swarm-agent validate packages/agents/community/<name>/<name>.yaml
```

Failures: missing fields, invalid types, system prompt file not
found, ability score out of range. The validator is the same one
the API runs at startup; a clean validate locally is a clean load
in production.

## 5. Test the agent

There's no per-agent test file by convention — agents are tested
through `packages/core/tests/test_runtime.py` (which exercises the
dispatch path with all builtins). Run that suite after adding your
agent to make sure nothing about your YAML breaks the registry:

```bash
uv run pytest packages/core/tests/test_runtime.py -q
```

For community agents, that's enough.

For builtins, also exercise the orchestrator integration:

```bash
uv run pytest packages/core/tests/test_orchestrator_concurrency.py -q
```

## 6. Submit

- **Community**: open a PR against `packages/agents/community/`.
  Include the YAML, the prompts dir, and at least one example prompt
  in the PR body showing how the orchestrator would dispatch it.
- **Builtin**: file an
  [agent submission issue](https://github.com/aidancorrell/swarm-management/issues/new?template=agent_submission.yml)
  first to discuss the role. Builtin PRs need maintainer sign-off
  because changes here ripple through the planner.

## Checklist

- [ ] YAML validates (`swarm-agent validate …`)
- [ ] System prompt has explicit style + "what you don't do" sections
- [ ] Abilities matrix calibrated honestly against builtins
- [ ] `pytest packages/core/tests/test_runtime.py -q` passes
- [ ] Community: PR includes example prompts in the body
- [ ] Builtin: maintainer signed off on the role
