"""SQLAlchemy async engine + ORM models for job + codebase persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, Text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import get_settings

# pgvector is a Postgres-only extension; fall back to Text on SQLite.
try:
    from pgvector.sqlalchemy import Vector as _Vector

    _EMBEDDING_TYPE = _Vector(1536)
except ImportError:
    _EMBEDDING_TYPE = Text  # type: ignore[assignment]


class Base(DeclarativeBase):
    pass


class JobRecord(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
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


def make_engine():
    settings = get_settings()
    return create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)


def make_session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)
