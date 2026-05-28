"""Current-user and workspace discovery endpoints.

  GET /me          — user identity + active workspace
  GET /workspaces  — workspaces the caller has access to
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select

from ..auth import SOLO_USER_ID, AuthContext, get_auth_context
from ..db import (
    SOLO_ORG_ID,
    SOLO_WORKSPACE_ID,
    MembershipRecord,
    UserRecord,
    WorkspaceRecord,
)

router = APIRouter(tags=["me"])


class MeOut(BaseModel):
    user_id: str
    github_login: str | None = None
    name: str | None = None
    email: str | None = None
    avatar_url: str | None = None
    active_workspace_id: str
    active_org_id: str
    role: str
    is_solo: bool


class WorkspaceOut(BaseModel):
    id: str
    org_id: str
    name: str
    role: str
    created_at: datetime


@router.get("/me", response_model=MeOut)
async def me(
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> MeOut:
    if ctx.is_solo:
        return MeOut(
            user_id=SOLO_USER_ID,
            github_login=None,
            name="Solo",
            active_workspace_id=SOLO_WORKSPACE_ID,
            active_org_id=SOLO_ORG_ID,
            role="owner",
            is_solo=True,
        )

    async with request.app.state.session_factory() as session:
        user = await session.get(UserRecord, ctx.user_id)
        return MeOut(
            user_id=ctx.user_id,
            github_login=user.github_login if user else None,
            name=user.name if user else None,
            email=user.email if user else None,
            avatar_url=user.avatar_url if user else None,
            active_workspace_id=ctx.workspace_id,
            active_org_id=ctx.org_id,
            role=ctx.role,
            is_solo=False,
        )


@router.get("/workspaces", response_model=list[WorkspaceOut])
async def list_workspaces(
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> list[WorkspaceOut]:
    if ctx.is_solo:
        async with request.app.state.session_factory() as session:
            ws = await session.get(WorkspaceRecord, SOLO_WORKSPACE_ID)
            if ws is None:
                return []
            return [
                WorkspaceOut(
                    id=ws.id,
                    org_id=ws.org_id,
                    name=ws.name,
                    role="owner",
                    created_at=ws.created_at,
                )
            ]

    async with request.app.state.session_factory() as session:
        memberships = (
            await session.execute(
                select(MembershipRecord).where(MembershipRecord.user_id == ctx.user_id)
            )
        ).scalars().all()
        org_ids = [m.org_id for m in memberships]
        role_by_org = {m.org_id: m.role for m in memberships}
        if not org_ids:
            return []
        result = await session.execute(
            select(WorkspaceRecord)
            .where(WorkspaceRecord.org_id.in_(org_ids))
            .order_by(WorkspaceRecord.created_at)
        )
        out: list[WorkspaceOut] = []
        for ws in result.scalars():
            out.append(
                WorkspaceOut(
                    id=ws.id,
                    org_id=ws.org_id,
                    name=ws.name,
                    role=role_by_org.get(ws.org_id, "member"),
                    created_at=ws.created_at,
                )
            )
        return out
