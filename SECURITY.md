# Security Policy

Thanks for taking the time to look at swarm's security. This project
runs sandboxed code, stores per-workspace secrets, exchanges GitHub
installation tokens, and talks to multiple LLM providers — there's real
attack surface here, and we'd much rather hear about a problem from
you than read about it on Twitter.

## Supported versions

swarm is pre-1.0. Only `main` is supported for security fixes. Tagged
releases are best-effort.

| Version | Supported |
|---------|-----------|
| `main`  | ✅        |
| Tagged releases | Best-effort, latest minor only |
| Forks / community agents | ❌ — please contact the fork maintainer |

## Reporting a vulnerability

**Please do not file a public GitHub issue for security reports.**

Report privately via either:

- **GitHub Security Advisories** — preferred. Use the
  ["Report a vulnerability"](https://github.com/aidancorrell/swarm-management/security/advisories/new)
  button on the repo's Security tab. This keeps the report private
  until a fix ships and gives us a CVE workflow.
- **Email** — `security@swarm.dev`  *(placeholder address — replace
  with your real contact before opening signups)*.

Please include:

- A description of the issue and its impact.
- Reproduction steps or a minimal proof-of-concept.
- The commit SHA / version where you observed it.
- Your assessment of severity (so we can triage).

## Response targets

- **Acknowledge** receipt within **2 business days**.
- **Initial triage + severity assessment** within **5 business days**.
- **Fix or mitigation plan** communicated within **14 days** for
  high/critical issues, **30 days** for medium.
- **Public disclosure** coordinated with the reporter — typically
  after a fix ships, with credit if desired.

## In scope

- Authentication / authorization bypass (solo and multi-tenant modes).
- JWT verification flaws in `apps/api/src/swarm_api/auth.py`.
- Sandbox escapes from `docker/sandbox/` or the `direct` sandbox mode.
- Path-traversal in `target_dir.py` or any user-supplied workspace path.
- Webhook signature bypass on `/github/webhook`.
- Secret exfiltration via agent prompts, tool calls, logs, or LLM
  responses. (Per-workspace Fernet-encrypted secrets must never end up
  in an agent's context window or in `/jobs/<id>/spec` / `/plan`
  output.)
- Provider-token leakage between workspaces.
- SSRF via repo ingestion or webhook payloads.
- SQL injection / mass-assignment in any route under `apps/api`.
- Container escape from the sandboxed runner image.

## Out of scope

- Findings against a self-hosted instance that you operate without
  applying the most recent `main`.
- Self-XSS, attacks requiring physical access, or social engineering of
  contributors.
- Denial of service through obvious resource exhaustion of *your own*
  self-hosted instance (open an issue or a PR with rate-limit defaults
  if you'd like better defaults shipped).
- Stub credentials shipped in `.env.example` or in the source as
  `stub-…-replace-me` defaults — these are flagged as stubs and the
  app fails loud when they're left in place with `AUTH_SECRET` set.
- Issues in third-party dependencies that haven't been triaged by the
  upstream project. (We do accept reports for vulnerable transitive
  deps we should pin or replace.)

## Safe harbor

We will not pursue legal action against researchers who:

- Make a good-faith effort to avoid privacy violations, data
  destruction, and service degradation.
- Only interact with accounts they own or have explicit permission
  from the account owner to access.
- Give us a reasonable window to fix the issue before public
  disclosure.

If in doubt, ask first.

## Credit

We're happy to credit reporters in the release notes / advisory once
the fix ships, unless you prefer to stay anonymous.
