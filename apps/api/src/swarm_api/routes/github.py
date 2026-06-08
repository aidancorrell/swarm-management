"""GitHub App routes — installation callback, webhook receiver,
workspace installation listing.

  GET  /github/app                  → metadata about the configured App
                                       (used by the connector UI to
                                       generate the "Install" link).
  GET  /github/install/callback     → User lands here after installing
                                       the App; we record the
                                       (workspace ↔ installation) link.
  GET  /github/installations        → installations linked to the
                                       active workspace.
  POST /github/webhook              → HMAC-verified webhook receiver
                                       (dispatch is stubbed today;
                                       see ROADMAP B4-followup).

The App credentials (GITHUB_APP_ID + GITHUB_APP_PRIVATE_KEY) must be
configured on the server. When they aren't, the routes return 503.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import secrets as stdlib_secrets
from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select

from .. import auto_pipeline, github_app
from ..auth import AuthContext, get_auth_context
from ..config import get_settings
from ..db import GitHubInstallationRecord
from ..deps import get_provider_registry
from ..logging import get_logger
from ..rate_limit import WEBHOOK_LIMITER, make_ip_rate_limit_dep

router = APIRouter(prefix="/github", tags=["github"])
log = get_logger(__name__)

# Long-lived references for fire-and-forget tasks so the GC doesn't
# cancel them mid-flight (RUF006).
_bg_tasks: set[asyncio.Task] = set()


def _require_app_configured() -> tuple[str, str]:
    settings = get_settings()
    if not settings.github_app_id or not settings.github_app_private_key:
        raise HTTPException(
            status_code=503,
            detail="GitHub App is not configured (GITHUB_APP_ID / GITHUB_APP_PRIVATE_KEY)",
        )
    return settings.github_app_id, settings.github_app_private_key


class AppInfoOut(BaseModel):
    configured: bool
    app_name: str
    install_url: str | None


@router.get("/app", response_model=AppInfoOut)
async def app_info() -> AppInfoOut:
    """Tells the frontend whether the App is configured and where to
    send users to install it. Does not require auth — the answer is the
    same for every visitor on a given deployment."""
    settings = get_settings()
    if not settings.github_app_name:
        return AppInfoOut(configured=False, app_name="", install_url=None)
    return AppInfoOut(
        configured=bool(settings.github_app_id and settings.github_app_private_key),
        app_name=settings.github_app_name,
        install_url=f"https://github.com/apps/{settings.github_app_name}/installations/new",
    )


@router.get("/installations")
async def list_workspace_installations(
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> list[dict]:
    """Installations linked to the active workspace."""
    async with request.app.state.session_factory() as session:
        result = await session.execute(
            select(GitHubInstallationRecord).where(
                GitHubInstallationRecord.workspace_id == ctx.workspace_id
            )
        )
        return [
            {
                "id": r.id,
                "github_installation_id": r.github_installation_id,
                "account_login": r.account_login,
                "account_type": r.account_type,
                "suspended_at": r.suspended_at.isoformat() if r.suspended_at else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in result.scalars()
        ]


@router.get("/install/callback")
async def install_callback(
    request: Request,
    installation_id: str,
    setup_action: str = "install",
    ctx: AuthContext = Depends(get_auth_context),
) -> RedirectResponse:
    """User lands here after installing the GitHub App.

    The `installation_id` query param is set by GitHub. We mint an App
    JWT, fetch the installation metadata, then upsert a
    `GitHubInstallationRecord` linking it to the active workspace.
    """
    app_id, private_key = _require_app_configured()
    settings = get_settings()

    app_jwt = github_app.mint_app_jwt(app_id, private_key)
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{github_app.GITHUB_API}/app/installations/{installation_id}",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
    if resp.status_code != 200:
        log.warning(
            "github.install.lookup_failed",
            installation_id=installation_id,
            status=resp.status_code,
        )
        raise HTTPException(
            status_code=502,
            detail=f"GitHub returned {resp.status_code} while looking up installation",
        )
    data = resp.json()
    account = data.get("account") or {}
    login = account.get("login", "")
    account_type = account.get("type", "")
    suspended_at_raw = data.get("suspended_at")
    suspended_at = (
        datetime.fromisoformat(suspended_at_raw.replace("Z", "+00:00"))
        if suspended_at_raw
        else None
    )

    now = datetime.now(UTC)
    async with request.app.state.session_factory() as session:
        existing = (
            await session.execute(
                select(GitHubInstallationRecord).where(
                    GitHubInstallationRecord.workspace_id == ctx.workspace_id,
                    GitHubInstallationRecord.github_installation_id == installation_id,
                )
            )
        ).scalars().first()
        if existing is None:
            session.add(
                GitHubInstallationRecord(
                    id=f"gh_{stdlib_secrets.token_hex(8)}",
                    workspace_id=ctx.workspace_id,
                    github_installation_id=installation_id,
                    account_login=login,
                    account_type=account_type,
                    suspended_at=suspended_at,
                    created_at=now,
                    updated_at=now,
                )
            )
        else:
            existing.account_login = login
            existing.account_type = account_type
            existing.suspended_at = suspended_at
            existing.updated_at = now
        await session.commit()

    log.info(
        "github.install.linked",
        workspace_id=ctx.workspace_id,
        installation_id=installation_id,
        account_login=login,
        setup_action=setup_action,
    )

    return RedirectResponse(
        url=f"{settings.public_origin}/app?github_installed={installation_id}",
        status_code=302,
    )


# ---------------------------------------------------------------------------
# Webhook receiver (B4 — verification only, dispatch is stubbed)
# ---------------------------------------------------------------------------


def _verify_signature(secret: str, payload: bytes, signature_header: str | None) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = (
        "sha256="
        + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    )
    return hmac.compare_digest(expected, signature_header)


async def _resolve_workspace_from_installation(
    request: Request, installation_id: str
) -> str | None:
    """Map a GitHub installation id back to its swarm workspace_id."""
    async with request.app.state.session_factory() as session:
        result = await session.execute(
            select(GitHubInstallationRecord).where(
                GitHubInstallationRecord.github_installation_id == installation_id,
                GitHubInstallationRecord.suspended_at.is_(None),
            )
        )
        row = result.scalars().first()
        return row.workspace_id if row else None


async def _handle_swarm_mention(
    request: Request,
    payload: dict,
    *,
    is_pull_request_review: bool = False,
) -> None:
    """Dispatch an `@swarm <prompt>` mention to the full pipeline.

    Runs in a background task so the webhook response stays fast. The
    pipeline result is posted back as a comment on the originating
    issue / PR.
    """
    installation = payload.get("installation") or {}
    installation_id = str(installation.get("id") or "")
    if not installation_id:
        return
    workspace_id = await _resolve_workspace_from_installation(
        request, installation_id
    )
    if workspace_id is None:
        log.info(
            "github.swarm_mention.no_workspace",
            installation_id=installation_id,
        )
        return

    comment = payload.get("comment") or {}
    body_text = comment.get("body") or ""
    prompt = auto_pipeline.parse_swarm_mention(body_text)
    if prompt is None:
        return

    # The repo + issue/PR number we'll post back to.
    repo = payload.get("repository") or {}
    repo_full_name = repo.get("full_name") or ""
    issue = payload.get("issue") or payload.get("pull_request") or {}
    issue_number = issue.get("number")

    log.info(
        "github.swarm_mention.dispatched",
        workspace_id=workspace_id,
        repo=repo_full_name,
        issue_number=issue_number,
        prompt_len=len(prompt),
        is_pr_review=is_pull_request_review,
    )

    settings = get_settings()

    async def _run() -> None:
        from ..github import post_pr_comment

        # Resolve the provider registry inside the background task: it
        # raises 503 when no LLM provider is configured, and a webhook
        # receipt must still be acked with 204 rather than failing the
        # delivery. A missing provider is logged here, not surfaced to
        # GitHub.
        try:
            provider_registry = get_provider_registry()
        except Exception as exc:
            log.warning(
                "github.swarm_mention.no_provider",
                workspace_id=workspace_id,
                error=str(exc),
            )
            return

        try:
            final = await auto_pipeline.run_full_pipeline(
                request=request,
                provider_registry=provider_registry,
                settings=settings,
                workspace_id=workspace_id,
                prompt=prompt,
            )
        except Exception as exc:
            log.exception(
                "github.swarm_mention.pipeline_error",
                workspace_id=workspace_id,
                error=str(exc),
            )
            return

        if not (repo_full_name and issue_number):
            return

        # Best-effort follow-up comment. Token resolution mirrors what
        # the /jobs route does so multi-tenant + self-host both work.
        try:
            token = await github_app.installation_token(
                installation_id=installation_id,
                app_id=settings.github_app_id,
                private_key_pem=settings.github_app_private_key,
            )
        except Exception:
            token = settings.github_token
        if not token:
            return

        status_emoji = "✅" if final.status.value == "completed" else "⚠️"
        body = (
            f"{status_emoji} **swarm {final.status.value}** "
            f"— job `{final.job_id}`\n\n"
        )
        if final.error:
            body += f"> {final.error}\n\n"
        if settings.public_origin:
            body += f"Replay: {settings.public_origin}/jobs/{final.job_id}\n"

        try:
            await post_pr_comment(
                repo_url=f"https://github.com/{repo_full_name}",
                pr_number=int(issue_number),
                body=body,
                github_token=token,
            )
        except Exception as exc:
            log.warning(
                "github.swarm_mention.comment_failed",
                repo=repo_full_name,
                issue_number=issue_number,
                error=str(exc),
            )

    task = asyncio.create_task(_run())
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


async def _handle_installation_event(
    request: Request, payload: dict
) -> None:
    """Handle installation lifecycle events.

    `installation.deleted` and `installation.suspend` mark the linked
    row as suspended so we stop trying to use the installation for
    pending PRs. `installation.unsuspend` clears the suspension.
    Unknown actions are ignored.
    """
    action = payload.get("action") or ""
    installation = payload.get("installation") or {}
    installation_id = str(installation.get("id") or "")
    if not installation_id:
        return

    now = datetime.now(UTC)
    async with request.app.state.session_factory() as session:
        result = await session.execute(
            select(GitHubInstallationRecord).where(
                GitHubInstallationRecord.github_installation_id == installation_id
            )
        )
        rows = list(result.scalars())
        if not rows:
            return

        if action in {"deleted", "suspend"}:
            for row in rows:
                row.suspended_at = now
                row.updated_at = now
            log.info(
                "github.install.suspended",
                action=action,
                installation_id=installation_id,
                affected=len(rows),
            )
        elif action == "unsuspend":
            for row in rows:
                row.suspended_at = None
                row.updated_at = now
            log.info(
                "github.install.unsuspended",
                installation_id=installation_id,
                affected=len(rows),
            )
        await session.commit()


@router.post(
    "/webhook",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(make_ip_rate_limit_dep(WEBHOOK_LIMITER))],
)
async def webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
) -> None:
    """GitHub webhook receiver. Verifies the HMAC signature, dispatches
    a small set of events, returns 204. The richer dispatch (issue
    mentions, PR comments) lands as a follow-up — see ROADMAP
    B4-followup-spawn.
    """
    settings = get_settings()
    if not settings.github_app_webhook_secret:
        raise HTTPException(
            status_code=503, detail="GITHUB_APP_WEBHOOK_SECRET not configured"
        )

    body = await request.body()
    if not _verify_signature(
        settings.github_app_webhook_secret, body, x_hub_signature_256
    ):
        log.warning(
            "github.webhook.bad_signature",
            gh_event=x_github_event,
            delivery=x_github_delivery,
        )
        raise HTTPException(status_code=401, detail="invalid signature")

    log.info(
        "github.webhook.received",
        gh_event=x_github_event,
        delivery=x_github_delivery,
        size=len(body),
    )

    try:
        payload = json.loads(body.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return

    if x_github_event == "installation":
        await _handle_installation_event(request, payload)
    elif x_github_event == "issue_comment" and payload.get("action") == "created":
        await _handle_swarm_mention(request, payload)
    elif (
        x_github_event == "pull_request_review_comment"
        and payload.get("action") == "created"
    ):
        await _handle_swarm_mention(
            request, payload, is_pull_request_review=True
        )
