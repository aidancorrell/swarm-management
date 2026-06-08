# Contributing to swarm

Thanks for showing up. This is an early-stage OSS project — a few
contributions go a long way right now.

## Ground rules

- Be excellent to each other. The [Code of Conduct](./CODE_OF_CONDUCT.md)
  applies everywhere — issues, PRs, Discussions, agent registry
  submissions.
- Security issues go to [SECURITY.md](./SECURITY.md), not public
  issues.
- Before starting non-trivial work, please open a Discussion or an
  issue first so we don't both build the same thing.

## What we'd love help with

Concrete starting points, ordered by approachability:

1. **Bug reports + reproductions.** File via the issue template; a
   minimal repro is the single most valuable thing you can hand us.
2. **Community agents.** New roles, language coverage, framework
   experts. See `packages/agents/community/` (real examples live
   there) and the
   [walkthrough](./docs/contributing-write-an-agent.md).
3. **Provider adapters.** New LLM providers go in
   `packages/core/src/swarm_core/providers/`. Existing ones are
   Anthropic, OpenAI, Gemini, Ollama —
   [walkthrough](./docs/contributing-add-a-provider.md).
4. **New tools** that agents can call (HTTP fetch, git operations,
   format conversion, etc.) —
   [walkthrough](./docs/contributing-add-a-tool.md).
5. **Docs.** `docs/quickstart.md`, `docs/architecture.md`, `docs/cli.md`
   are markdown. PRs welcome.
6. **Roadmap items.** [ROADMAP.md](./ROADMAP.md) lists Phase 0–4 work.
   Items marked **P*.X** (and **C*** for community-OSS additions)
   are the canonical ids; reference them in commit messages and PR
   titles.

## Dev environment

5-minute setup is in [`docs/quickstart.md`](./docs/quickstart.md).
TL;DR:

```bash
git clone https://github.com/aidancorrell/swarm-management.git
cd swarm-management
uv sync --all-packages --all-extras
pnpm install                          # see "Known broken locally" below
cp .env.example .env                  # set ANTHROPIC_API_KEY at minimum
```

Python is a `uv` workspace; JS/TS is a `pnpm` workspace.

### Known broken locally

`pnpm install` may fail on Node 23 because of a stale corepack signing
key. Either `npm i -g corepack@latest`, install pnpm standalone
(`brew install pnpm`), or downgrade to Node 20. CI uses a clean Node 20
runner and is unaffected.

## Running tests + lint

```bash
uv run pytest             # full backend suite (~292 tests)
uv run ruff check .       # lint
pnpm --filter @swarm/web typecheck
pnpm --filter @swarm/web lint
```

CI runs all four on every PR — see `.github/workflows/ci.yml`. If you
have [`pre-commit`](https://pre-commit.com/) installed, run
`pre-commit install` once and ruff will fire on every commit.

A subset of tests for one file:

```bash
uv run pytest packages/core/tests/test_runtime.py -q
```

## Architecture quirks worth knowing

- **Provider routing:** `AgentRuntime` dispatches per
  `agent.model.provider`. Add new providers in
  `packages/core/src/swarm_core/providers/` and register them in
  `ProviderRegistry`.
- **Phase 0 agent schema is locked.** Changes to
  `packages/core/src/swarm_core/agents/schema.py` need maintainer
  sign-off before review — open a Discussion first.
- **Pydantic v2 `extra="forbid"`** on the run schema means unknown
  fields are rejected. Move slowly.
- **`claude-opus-4-7` rejects `temperature`** — omit it for any agent
  using that model.
- **OpenAPI snapshot test** guards the public contract. Intentional
  changes regenerate with
  `UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest apps/api/tests/test_openapi_snapshot.py`.

Read [`CLAUDE.md`](./CLAUDE.md) for the longer list of non-obvious
patterns.

## Commit conventions

We use [Conventional Commits](https://www.conventionalcommits.org/).

- `feat(scope): …` — user-visible new behaviour.
- `fix(scope): …` — bug fixes.
- `docs(scope): …` — docs only.
- `refactor(scope): …`, `test(scope): …`, `chore(scope): …` as
  appropriate.

Scopes we use: `core`, `api`, `web`, `cli`, `sdk`, `agents`, `docker`,
`docs`, `ci`, `roadmap`.

Body should explain *why*, not what. Reference a ROADMAP **P*.X** id
when closing one out, e.g. `Closes P1.5`.

## Pull request checklist

The PR template repeats this; you can fill in the boxes as you go.

- [ ] Tests added / updated (or N/A with reason).
- [ ] `uv run pytest` passes locally.
- [ ] `uv run ruff check .` passes locally.
- [ ] `pnpm --filter @swarm/web typecheck` passes locally (if you
      touched anything in `apps/web/`).
- [ ] OpenAPI snapshot regenerated if you changed the API surface.
- [ ] ROADMAP.md updated if you closed a follow-up or added a new
      stub.
- [ ] No credentials / secrets / API keys in the diff.

## AI-generated PRs

We use AI tools ourselves — most of this codebase has Claude's
fingerprints on it. We welcome AI-assisted contributions with two
asks:

1. **You read and understand every line** before submitting. PRs that
   show no human review (broken imports, hallucinated APIs, "fixes"
   that change unrelated files) will be closed.
2. **Disclose in the PR body** if the PR is substantially
   AI-authored. We don't penalise it; we just want to know.

## Submitting a community agent

Full walkthrough: [`docs/contributing-write-an-agent.md`](./docs/contributing-write-an-agent.md).
Short version:

1. `uv run swarm-agent new --name your-agent --community` scaffolds
   the YAML + prompt skeleton in `packages/agents/community/`.
2. `uv run swarm-agent validate` against the YAML — must pass.
3. Open a PR. Include example prompts in the PR body showing how
   the orchestrator would dispatch the agent.
4. PRs to `packages/agents/builtin/` are reviewed more strictly —
   builtin agents are part of the supported product surface and
   subject to the Phase 0 schema gate.

## Questions

Open a [GitHub Discussion](https://github.com/aidancorrell/swarm-management/discussions)
for anything that isn't clearly a bug. Issues should be reproducible
bugs or actionable feature requests.
