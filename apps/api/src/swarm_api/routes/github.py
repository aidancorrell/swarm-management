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

from .. import github_app
from ..auth import AuthContext, get_auth_context
from ..config import get_settings
from ..db import GitHubInstallationRecord
from ..logging import get_logger

router = APIRouter(prefix="/github", tags=["github"])
log = get_logger(__name__)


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
        url=f"{settings.public_origin}/?github_installed={installation_id}",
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


@router.post("/webhook", status_code=status.HTTP_204_NO_CONTENT)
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

    if x_github_event == "installation":
        try:
            payload = json.loads(body.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        await _handle_installation_event(request, payload)
    # TODO (B4-followup-spawn): issue_comment, pull_request_review_comment.
