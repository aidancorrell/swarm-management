from __future__ import annotations

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from swarm_api.db import (
    SOLO_ORG_ID,
    SOLO_WORKSPACE_ID,
    Base,
    OrgRecord,
    WorkspaceRecord,
    ensure_solo_tenancy,
)


async def test_ensure_solo_tenancy_creates_org_and_workspace() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    await ensure_solo_tenancy(factory)

    async with factory() as session:
        org = await session.get(OrgRecord, SOLO_ORG_ID)
        assert org is not None
        assert org.slug == "solo"
        ws = await session.get(WorkspaceRecord, SOLO_WORKSPACE_ID)
        assert ws is not None
        assert ws.org_id == SOLO_ORG_ID


async def test_ensure_solo_tenancy_is_idempotent() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    # Call twice — should not raise or duplicate.
    await ensure_solo_tenancy(factory)
    await ensure_solo_tenancy(factory)

    async with factory() as session:
        org = await session.get(OrgRecord, SOLO_ORG_ID)
        assert org is not None
