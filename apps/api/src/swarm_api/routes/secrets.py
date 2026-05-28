"""Per-workspace secret management.

Write-only API surface for the values:

  POST   /secrets         {"name": "...", "value": "..."}  → 204
  GET    /secrets         → ["name1", "name2", ...]   (no values)
  DELETE /secrets/{name}  → 204

Workspace scope comes from the AuthContext — there's no path parameter
for workspace_id; the active workspace is implicit in the session.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from .. import secrets_store
from ..auth import AuthContext, get_auth_context
from ..config import get_settings

router = APIRouter(prefix="/secrets", tags=["secrets"])


class SecretIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    value: str = Field(min_length=1)


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
async def put_secret(
    body: SecretIn,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> None:
    settings = get_settings()
    if not settings.secrets_master_key:
        raise HTTPException(
            status_code=503,
            detail="SECRETS_MASTER_KEY not configured on this server",
        )
    try:
        await secrets_store.put_secret(
            request.app.state.session_factory,
            workspace_id=ctx.workspace_id,
            name=body.name,
            value=body.value,
            master_key=settings.secrets_master_key,
        )
    except secrets_store.SecretsError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("", response_model=list[str])
async def list_secrets(
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> list[str]:
    return await secrets_store.list_secret_names(
        request.app.state.session_factory,
        workspace_id=ctx.workspace_id,
    )


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_secret(
    name: str,
    request: Request,
    ctx: AuthContext = Depends(get_auth_context),
) -> None:
    deleted = await secrets_store.delete_secret(
        request.app.state.session_factory,
        workspace_id=ctx.workspace_id,
        name=name,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail=f"secret {name!r} not found")
