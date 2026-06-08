# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
from `0.1.0` onward.

## [Unreleased]

### Added
- MIT license at the repo root and SPDX metadata in `pyproject.toml`.
- `SECURITY.md` with a private-disclosure path via GitHub Security
  Advisories.
- `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1).
- `CONTRIBUTING.md` covering dev setup, commit conventions, the agent
  schema gate, and the AI-PR policy.
- `.github/` community plumbing: bug / feature / agent-submission issue
  templates, PR template, `CODEOWNERS`, and Dependabot config for pip,
  npm, and github-actions.
- `.pre-commit-config.yaml` running ruff and basic file hygiene checks.
- Fail-loud guard in `apps/web/auth.ts`: throws at module load when
  `AUTH_SECRET` is set but `GITHUB_OAUTH_CLIENT_ID` / `_SECRET` are
  still the `stub-…-replace-me` defaults.
- Phased `ROADMAP.md` rewrite (Phases 0–5) replacing the day-by-day
  list with referenceable `P*.X` ids.
- README rewritten for new readers — leads with what the product does
  and a screenshot slot instead of an internal phase-status table.

### Changed
- `README.md` — phase-status content moved to `ROADMAP.md`.

### Verified
- Frontend typecheck baseline: `pnpm --filter @swarm/web typecheck`
  and `pnpm --filter @swarm/web lint` both run clean on pnpm 9.12.3
  (matches CI). Closes P1.4.
- Fail-loud guard smoke-tested via `next build`: solo mode (no
  `AUTH_SECRET`) builds cleanly; multi-tenant mode with stub OAuth
  creds aborts the build with the expected error message pointing at
  the GitHub OAuth App registration.

### Notes
This release is pre-1.0; the public API surface and CLI flags may
still change.

[Unreleased]: https://github.com/aidancorrell/swarm-management/compare/HEAD...HEAD
