"""SQLAlchemy async engine + ORM models for job + codebase persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Text,
    UniqueConstraint,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import get_settings

# pgvector is a Postgres-only extension; fall back to Text on SQLite.
try:
    from pgvector.sqlalchemy import Vector as _Vector

    _EMBEDDING_TYPE = _Vector(1536)
except ImportError:
    _EMBEDDING_TYPE = Text


# Reserved IDs for the "solo mode" backfill. When AUTH_SECRET is unset the
# whole installation runs as a single tenant and every row attaches here.
SOLO_ORG_ID = "solo"
SOLO_WORKSPACE_ID = "solo-default"


class Base(DeclarativeBase):
    pass


# --- Tenancy ---------------------------------------------------------------


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    github_id: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    github_login: Mapped[str | None] = mapped_column(Text, nullable=True)
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OrgRecord(Base):
    __tablename__ = "orgs"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MembershipRecord(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "org_id", name="uq_membership"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[str] = mapped_column(
        Text, ForeignKey("orgs.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(Text)  # owner|admin|member
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WorkspaceRecord(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    org_id: Mapped[str] = mapped_column(
        Text, ForeignKey("orgs.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SecretRecord(Base):
    __tablename__ = "secrets"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name", name="uq_secret_name_per_workspace"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text, ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(Text)
    # Fernet ciphertext — base64-url-safe bytes that already contain the
    # nonce and HMAC. The master key never lands on disk.
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class GitHubInstallationRecord(Base):
    """A GitHub App installation linked to a workspace.

    One workspace can connect multiple installations (e.g. personal +
    org). One installation can also belong to multiple workspaces in
    principle, but we enforce uniqueness here to match GitHub's model
    where an installation maps to one billing account.
    """

    __tablename__ = "github_installations"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "github_installation_id",
            name="uq_install_per_workspace",
        ),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text, ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    github_installation_id: Mapped[str] = mapped_column(Text, index=True)
    account_login: Mapped[str] = mapped_column(Text)
    account_type: Mapped[str] = mapped_column(Text)  # User | Organization
    suspended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --- Job / repo data (now workspace-scoped) --------------------------------


class JobRecord(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        default=SOLO_WORKSPACE_ID,
    )
    plan_json: Mapped[str] = mapped_column(Text)  # Plan.model_dump_json()
    spec: Mapped[str] = mapped_column(Text)
    job_json: Mapped[str] = mapped_column(Text)  # JobRun.model_dump_json()
    pr_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RepoRecord(Base):
    __tablename__ = "repos"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        default=SOLO_WORKSPACE_ID,
    )
    name: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text)  # local filesystem path (absolute)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)  # original URL
    status: Mapped[str] = mapped_column(
        Text, default="pending"
    )  # pending|ingesting|ready|failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    symbol_count: Mapped[int] = mapped_column(Integer, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SymbolRecord(Base):
    __tablename__ = "symbols"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    repo_id: Mapped[str] = mapped_column(Text, index=True)
    file_path: Mapped[str] = mapped_column(Text)  # relative to repo root
    language: Mapped[str] = mapped_column(Text)  # python|typescript|go|rust|unknown
    symbol_type: Mapped[str] = mapped_column(Text)  # function|class|method|import
    name: Mapped[str] = mapped_column(Text, index=True)
    qualified_name: Mapped[str] = mapped_column(Text)  # e.g. "MyClass.my_method"
    line_start: Mapped[int] = mapped_column(Integer)
    line_end: Mapped[int] = mapped_column(Integer)


class CodeChunkRecord(Base):
    __tablename__ = "code_chunks"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    repo_id: Mapped[str] = mapped_column(Text, index=True)
    file_path: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    chunk_index: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    line_start: Mapped[int] = mapped_column(Integer)
    line_end: Mapped[int] = mapped_column(Integer)
    # Vector(1536) on Postgres; Text fallback on SQLite (tests).
    embedding: Mapped[list | None] = mapped_column(_EMBEDDING_TYPE, nullable=True)


def make_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)


async def ensure_solo_tenancy(session_factory: async_sessionmaker) -> None:
    """Idempotently create the solo org + default workspace.

    The Alembic 0002 migration seeds these rows on Postgres. For SQLite
    (tests, quick-start) we run this from lifespan so create_all-based
    schemas have the same anchor row that foreign keys depend on.
    """
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    async with session_factory() as session:
        existing = await session.get(OrgRecord, SOLO_ORG_ID)
        if existing is None:
            session.add(
                OrgRecord(
                    id=SOLO_ORG_ID,
                    slug="solo",
                    display_name="Solo",
                    created_at=now,
                )
            )
        existing_ws = await session.get(WorkspaceRecord, SOLO_WORKSPACE_ID)
        if existing_ws is None:
            session.add(
                WorkspaceRecord(
                    id=SOLO_WORKSPACE_ID,
                    org_id=SOLO_ORG_ID,
                    name="default",
                    created_at=now,
                )
            )
        await session.commit()
