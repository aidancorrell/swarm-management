"""Auth context resolution.

Two modes:

1. **Solo mode** — `AUTH_SECRET` is unset. The API behaves like the
   pre-tenancy version: every request is the solo user against the
   solo-default workspace. This preserves the self-host single-tenant
   experience and keeps the existing tests passing unchanged.

2. **Multi-tenant mode** — `AUTH_SECRET` is set. Requests must carry an
   HS256-signed JWT in `Authorization: Bearer …` whose `sub` claim is
   the user id. The active workspace is selected via the
   `X-Workspace-Id` header; falls back to the user's first workspace if
   omitted. Membership is verified against the `memberships` table.

The JWT format is intentionally narrow: we don't decode Auth.js's
native session JWE here. The Next.js layer mints a separate API token
in this format (HS256, audience=`swarm-api`) from the session, which
keeps the Python side from having to track Auth.js internals.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select

from .config import get_settings
from .db import (
    SOLO_ORG_ID,
    SOLO_WORKSPACE_ID,
    MembershipRecord,
    UserRecord,
    WorkspaceRecord,
)

SOLO_USER_ID = "solo-user"


@dataclass
class AuthContext:
    user_id: str
    workspace_id: str
    org_id: str
    role: str  # owner|admin|member
    is_solo: bool = False


def _solo_context() -> AuthContext:
    return AuthContext(
        user_id=SOLO_USER_ID,
        workspace_id=SOLO_WORKSPACE_ID,
        org_id=SOLO_ORG_ID,
        role="owner",
        is_solo=True,
    )


def _decode_jwt(token: str, secret: str, audience: str, algorithm: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            audience=audience,
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"invalid token: {exc}",
        ) from exc


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return authorization[len("Bearer ") :].strip() or None


async def get_auth_context(
    request: Request,
    authorization: str | None = Header(default=None),
    x_workspace_id: str | None = Header(default=None),
) -> AuthContext:
    """FastAPI dependency that returns the AuthContext for the request."""
    settings = get_settings()

    if not settings.auth_secret:
        return _solo_context()

    token = _bearer_token(authorization)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing bearer token",
        )

    claims = _decode_jwt(
        token,
        settings.auth_secret,
        settings.auth_jwt_audience,
        settings.auth_jwt_algorithm,
    )
    user_id = claims.get("sub")
    if not isinstance(user_id, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="token missing sub claim",
        )

    session_factory = request.app.state.session_factory

    # Allow the provisioning endpoint through even when the user row does
    # not exist yet — that route's whole job is to create it.
    if request.url.path == "/auth/provision-user":
        return AuthContext(
            user_id=user_id,
            workspace_id="",
            org_id="",
            role="",
            is_solo=False,
        )

    async with session_factory() as session:
        user = await session.get(UserRecord, user_id)
        if user is None:
            raise HTTPException(status_code=403, detail="user not provisioned")

        # Resolve workspace: header > first membership's first workspace.
        if x_workspace_id:
            ws = await session.get(WorkspaceRecord, x_workspace_id)
            if ws is None:
                raise HTTPException(status_code=404, detail="workspace not found")
            membership = await session.execute(
                select(MembershipRecord).where(
                    MembershipRecord.user_id == user_id,
                    MembershipRecord.org_id == ws.org_id,
                )
            )
            row = membership.scalars().first()
            if row is None:
                raise HTTPException(
                    status_code=403, detail="no membership for that workspace's org"
                )
            return AuthContext(
                user_id=user_id,
                workspace_id=ws.id,
                org_id=ws.org_id,
                role=row.role,
            )

        # No header — pick the first org the user belongs to, then its
        # first workspace. This is sufficient for clients that don't yet
        # know about workspaces.
        first_membership = (
            await session.execute(
                select(MembershipRecord).where(MembershipRecord.user_id == user_id)
            )
        ).scalars().first()
        if first_membership is None:
            raise HTTPException(status_code=403, detail="user has no memberships")

        first_ws = (
            await session.execute(
                select(WorkspaceRecord).where(
                    WorkspaceRecord.org_id == first_membership.org_id
                )
            )
        ).scalars().first()
        if first_ws is None:
            raise HTTPException(
                status_code=500, detail="org has no workspaces (invariant violated)"
            )
        return AuthContext(
            user_id=user_id,
            workspace_id=first_ws.id,
            org_id=first_membership.org_id,
            role=first_membership.role,
        )


AuthContextDep = Depends(get_auth_context)
