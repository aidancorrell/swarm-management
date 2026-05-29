# GitHub App setup

This is the end-to-end recipe for registering the GitHub App that
unlocks Phase B:

- Real PR opening using installation tokens (not the legacy PAT)
- `@swarm <prompt>` mentions in issues / PR comments → spawned jobs
- Webhook delivery for install lifecycle events
- Check Runs surfaced on PRs (once B5 wiring lands)

The App is **separate** from the GitHub OAuth App used by Auth.js for
user sign-in (see `docs/github-oauth-setup.md` if/when that doc lands
— for now the inline notes in `.env.example` cover it). You need
both for the full hosted experience; self-host single-tenant only
needs this one if you want any GitHub integration at all.

---

## Prerequisites

- A GitHub account (or org) that will own the App.
- For local development: `ngrok` or a similar tunnel — GitHub needs
  to reach your webhook URL.
- About 10 minutes.

## 1. Pick the public origin

GitHub needs to redirect users to a callback URL after install, and
needs to POST webhooks to a URL it can reach.

- **Local dev:** run `ngrok http 8000`, copy the `https://…ngrok.io`
  URL. That's your `PUBLIC_ORIGIN`.
- **Hosted:** your real domain, e.g. `https://swarm.example.com`.

Set it in your `.env`:

```
PUBLIC_ORIGIN=https://abc123.ngrok.io
```

You'll need to restart the API process for the new value to take
effect — `swarm_api.config.get_settings` is cached.

## 2. Create the App

Open https://github.com/settings/apps/new (use your org's settings
URL if registering against an org instead of your personal account).

Fill in the form. Anything not listed below can stay at defaults.

### Basic information

| Field | Value |
|---|---|
| **GitHub App name** | Anything unique. Lowercase recommended; this becomes the URL slug. E.g. `swarm-bot-yourname`. |
| **Homepage URL** | `$PUBLIC_ORIGIN` (your origin from step 1). |
| **Setup URL** | `$PUBLIC_ORIGIN/github/install/callback` — this is what users hit right after they install the App. |
| **Redirect on update** | Leave checked. |

### Webhook

| Field | Value |
|---|---|
| **Webhook URL** | `$PUBLIC_ORIGIN/github/webhook` |
| **Webhook secret** | Generate any long random string: `openssl rand -hex 32`. Save it; you'll need it as `GITHUB_APP_WEBHOOK_SECRET`. |
| **SSL verification** | Enabled. |

### Permissions

Repository permissions (set each to **Read & write** unless noted):

- **Contents:** Read & write (push branches)
- **Issues:** Read-only (read `@swarm` mentions in issues)
- **Pull requests:** Read & write (open PRs, post comments)
- **Checks:** Read & write (post Check Runs — used by B5 wiring)
- **Metadata:** Read-only (always required; auto-selected)

Organization permissions: none required.

Account permissions: none required.

### Subscribe to events

Tick these:

- `Installation` — so we know when the App is added/removed/suspended
- `Installation repositories` — when repos are added/removed from an install
- `Issue comment` — to catch `@swarm` mentions in issues
- `Issues` — optional today, but lets us react to `opened/closed` events later
- `Pull request` — same; useful for future flows
- `Pull request review comment` — to catch `@swarm` mentions in PR review threads

### Where can this App be installed?

- **Only on this account** if you're testing privately.
- **Any account** if you eventually want to let strangers install it.

Click **Create GitHub App**.

## 3. Capture the credentials

After creation, GitHub shows the App page.

1. **App ID** — top of the page, near the App name. Save it as `GITHUB_APP_ID`.
2. **App slug** — the URL slug you picked. Save it as `GITHUB_APP_NAME`.
   You can read it off the URL: `https://github.com/apps/<slug>`.
3. **Private key** — scroll down to "Private keys" and click
   **Generate a private key**. A `.pem` file downloads. The contents
   of that file (full `-----BEGIN…END-----` block, with literal `\n`
   newlines preserved) becomes `GITHUB_APP_PRIVATE_KEY`.

   In `.env`, you can either keep it as a multi-line value:

   ```
   GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----
   MIIEpAIBAAKCAQEA…
   …
   -----END RSA PRIVATE KEY-----"
   ```

   …or, if your env loader doesn't like multi-line values, escape
   the newlines as literal `\n`:

   ```
   GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIB…\n-----END RSA PRIVATE KEY-----"
   ```

   `pydantic-settings` accepts both forms.

## 4. Wire it into `.env`

```
PUBLIC_ORIGIN=https://abc123.ngrok.io
GITHUB_APP_ID=123456
GITHUB_APP_NAME=swarm-bot-yourname
GITHUB_APP_WEBHOOK_SECRET=<the random string from step 2>
GITHUB_APP_PRIVATE_KEY=<-----BEGIN RSA PRIVATE KEY----- … END -----END RSA PRIVATE KEY-----  (one line or escaped)
```

Restart the API process.

## 5. Verify the configuration

```bash
curl http://localhost:8000/github/app
```

Should return:

```json
{
  "configured": true,
  "app_name": "swarm-bot-yourname",
  "install_url": "https://github.com/apps/swarm-bot-yourname/installations/new"
}
```

If `configured` is `false`, one of `GITHUB_APP_ID` /
`GITHUB_APP_PRIVATE_KEY` isn't set in the process environment.

## 6. Install the App on a test repo

1. Visit the `install_url` from the previous step (or open the
   `/app/settings` page in the web app and click "Connect a GitHub
   installation" in the GitHub section).
2. Pick the account/org and select **one** test repository.
3. GitHub redirects to `$PUBLIC_ORIGIN/github/install/callback?installation_id=…`,
   which lands in the FastAPI handler. The handler creates a
   `GitHubInstallationRecord` linking the install to your active
   workspace, then bounces you back to `/app?github_installed=…`.

Verify the row exists:

```bash
curl http://localhost:8000/github/installations
```

(In solo mode, no auth needed. In JWT mode, send the bearer token.)

## 7. Test webhook delivery

Open an issue in the test repo and post a comment:

```
@swarm say hello
```

Watch the API logs. You should see:

```
github.webhook.received { gh_event: "issue_comment", … }
github.swarm_mention.dispatched { workspace_id: "solo-default", repo: "you/test-repo", … }
```

The full pipeline (architect → planner → orchestrator) kicks off in
the background. With sane provider keys configured (`ANTHROPIC_API_KEY`
at minimum), the bot will eventually post a follow-up comment on
the issue with the job status + replay link.

If the HMAC signature check fails (401 on `/github/webhook`),
double-check that the webhook secret in the App settings matches
`GITHUB_APP_WEBHOOK_SECRET` in your env exactly.

## 8. Open a PR via the regular job flow

Optional sanity check that the installation-token path works for the
non-webhook PR flow too:

1. Connect a repo via the existing `/app` flow (paste a local path or
   GitHub URL).
2. Run a small mission with `open_pr: true`.
3. The job route calls `_resolve_github_token` which now prefers the
   installation token over the legacy `GITHUB_TOKEN` PAT. Look for
   `github.install_token.fallback` warnings in the logs — that
   indicates an installation token couldn't be minted (e.g. the App
   was suspended).

---

## Troubleshooting

### "GitHub App is not configured" (503 from `/github/install/callback`)

Either `GITHUB_APP_ID` or `GITHUB_APP_PRIVATE_KEY` is unset. Restart
the API after editing `.env`.

### "invalid signature" (401 from `/github/webhook`)

The HMAC verification failed. Causes:

- `GITHUB_APP_WEBHOOK_SECRET` env var doesn't match the secret you
  set on the App.
- Your tunnel (ngrok) is decoding/re-encoding the body. Confirm
  raw-body delivery — ngrok defaults are fine; reverse proxies that
  strip whitespace are not.

### "401 / not provisioned" from `/me` after sign-in

A1.3-followup-4: the swarm-token route is best-effort about calling
`/auth/provision-user`. If it failed (network hiccup, backend not
running at sign-in time), the user row doesn't exist yet. Re-hitting
`/api/auth/swarm-token` retries provisioning — easiest workaround
is a hard refresh of the app.

### Installation token requests return 404

The App's private key doesn't match the App ID. Double-check
`GITHUB_APP_ID` against the number at the top of the App settings
page on GitHub.

### Webhook deliveries show 502 in the GitHub UI

The backend is returning an error from a webhook handler. Open the
delivery in GitHub's UI ("Recent deliveries" tab on the App page),
copy the payload, and replay it with the right signature to debug
locally:

```bash
PAYLOAD='...'
SIG="sha256=$(echo -n "$PAYLOAD" | openssl dgst -sha256 -hmac "$GITHUB_APP_WEBHOOK_SECRET" | awk '{print $2}')"
curl -X POST http://localhost:8000/github/webhook \
  -H "X-Hub-Signature-256: $SIG" \
  -H "X-GitHub-Event: issue_comment" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD"
```

---

## What's still missing after this works

These are tracked in ROADMAP, but for completeness:

- **PR-review-comment dispatch** spawns a fresh job rather than
  retrying an existing task. (B4-spawn-followup-1)
- **Check Runs** aren't created during a job yet — the helpers
  exist in `github_app.py` but aren't wired into the orchestrator.
  (B5-followup)
- **No "🤖 working on it" ack comment** before the pipeline starts.
  (B4-spawn-followup-4)
- **Per-installation rate limit** is missing — a malicious `@swarm`
  storm in one issue can spawn unbounded jobs. (B4-spawn-followup-3)
