"""User provisioning endpoint.

`POST /auth/provision-user` is called by the Next.js layer right after
GitHub OAuth completes. It's idempotent: if the (user, personal org,
default workspace, owner membership) tuple already exists, it returns
the existing IDs without re-creating anything.

Server-to-server only: the route requires a valid API JWT, and we trust
the `sub` claim. The Next.js layer mints that JWT from the Auth.js
session immediately after sign-in.
"""

from __future__ import annotations

import secrets as stdlib_secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select

from ..auth import AuthContext, get_auth_context
from ..db import (
    MembershipRecord,
    OrgRecord,
    UserRecord,
    WorkspaceRecord,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class ProvisionRequest(BaseModel):
    github_id: str | None = None
    github_login: str | None = None
    name: str | None = None
    email: str | None = None
    avatar_url: str | None = None


class ProvisionResponse(BaseModel):
    user_id: str
    org_id: str
    workspace_id: str
    created: bool


@router.post("/provision-user", response_model=ProvisionResponse)
async def provision_user(
    body: ProvisionRequest,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> ProvisionResponse:
    if ctx.is_solo:
        raise HTTPException(
            status_code=400,
            detail="provisioning is only meaningful in multi-tenant (AUTH_SECRET) mode",
        )

    user_id = ctx.user_id
    now = datetime.now(UTC)

    async with request.app.state.session_factory() as session:
        user = await session.get(UserRecord, user_id)
        if user is not None:
            # Already provisioned — return their first workspace.
            membership = (
                await session.execute(
                    select(MembershipRecord).where(MembershipRecord.user_id == user_id)
                )
            ).scalars().first()
            if membership is not None:
                ws = (
                    await session.execute(
                        select(WorkspaceRecord).where(
                            WorkspaceRecord.org_id == membership.org_id
                        )
                    )
                ).scalars().first()
                if ws is not None:
                    return ProvisionResponse(
                        user_id=user_id,
                        org_id=membership.org_id,
                        workspace_id=ws.id,
                        created=False,
                    )

        # First-time provisioning: create user + personal org + workspace
        # + owner membership in a single transaction.
        slug_base = (body.github_login or user_id).lower().replace(" ", "-")
        # Ensure slug uniqueness by suffixing on collision.
        slug = slug_base
        attempt = 0
        while (
            await session.execute(select(OrgRecord).where(OrgRecord.slug == slug))
        ).scalars().first() is not None:
            attempt += 1
            slug = f"{slug_base}-{attempt}"

        org_id = f"org_{stdlib_secrets.token_hex(8)}"
        ws_id = f"ws_{stdlib_secrets.token_hex(8)}"

        if user is None:
            session.add(
                UserRecord(
                    id=user_id,
                    github_id=body.github_id,
                    github_login=body.github_login,
                    name=body.name,
                    email=body.email,
                    avatar_url=body.avatar_url,
                    created_at=now,
                )
            )
        session.add(
            OrgRecord(
                id=org_id,
                slug=slug,
                display_name=body.github_login or "Personal",
                created_at=now,
            )
        )
        session.add(
            WorkspaceRecord(
                id=ws_id,
                org_id=org_id,
                name="default",
                created_at=now,
            )
        )
        session.add(
            MembershipRecord(
                id=f"m_{stdlib_secrets.token_hex(8)}",
                user_id=user_id,
                org_id=org_id,
                role="owner",
                created_at=now,
            )
        )
        await session.commit()

        return ProvisionResponse(
            user_id=user_id,
            org_id=org_id,
            workspace_id=ws_id,
            created=True,
        )
