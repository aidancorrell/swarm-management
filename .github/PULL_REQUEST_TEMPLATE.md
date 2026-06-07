<!--
Thanks for the PR! A few quick asks below.
For context on conventions, see CONTRIBUTING.md.
-->

## Summary

<!-- One or two sentences on *why*. The diff already shows the *what*. -->

## Linked roadmap item

<!-- e.g. "Closes P1.5 — rate-limit /jobs/from-prompt". Delete if N/A. -->

## Test plan

<!-- Bullet what you ran, and what you eyeballed in the UI if applicable. -->

- [ ]
- [ ]

## Checklist

- [ ] Tests added / updated (or explain why N/A).
- [ ] `uv run pytest` passes locally.
- [ ] `uv run ruff check .` passes locally.
- [ ] `pnpm --filter @swarm/web typecheck` passes (if `apps/web/` changed).
- [ ] OpenAPI snapshot regenerated if the API surface changed
      (`UPDATE_OPENAPI_SNAPSHOT=1 uv run pytest apps/api/tests/test_openapi_snapshot.py`).
- [ ] `ROADMAP.md` updated if this closes a follow-up or adds a new stub.
- [ ] No credentials / secrets / API keys / `.env` values in the diff.

## AI disclosure

<!--
We use AI tools ourselves and welcome AI-assisted PRs. If this PR is
substantially AI-authored, please say so. Reviewers will still check that
every line was read and understood by a human before submission.
-->

- [ ] This PR is substantially AI-authored (Claude / Cursor / Copilot / other).
