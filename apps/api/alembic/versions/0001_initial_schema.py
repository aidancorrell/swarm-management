"""initial schema — jobs, repos, symbols, code_chunks

Revision ID: 0001_initial
Revises:
Create Date: 2026-05-28

Captures the pre-Alembic create_all() schema as the migration baseline.
The embedding column on code_chunks is pgvector(1536) on Postgres.

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _embedding_column() -> sa.Column:
    """Use pgvector on Postgres; fall back to Text elsewhere."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        try:
            from pgvector.sqlalchemy import Vector

            return sa.Column("embedding", Vector(1536), nullable=True)
        except ImportError:
            pass
    return sa.Column("embedding", sa.Text(), nullable=True)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "jobs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("plan_json", sa.Text(), nullable=False),
        sa.Column("spec", sa.Text(), nullable=False),
        sa.Column("job_json", sa.Text(), nullable=False),
        sa.Column("pr_url", sa.Text(), nullable=True),
        sa.Column("done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "repos",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("symbol_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "symbols",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("repo_id", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("symbol_type", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("qualified_name", sa.Text(), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
    )
    op.create_index("ix_symbols_repo_id", "symbols", ["repo_id"])
    op.create_index("ix_symbols_name", "symbols", ["name"])

    op.create_table(
        "code_chunks",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("repo_id", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        _embedding_column(),
    )
    op.create_index("ix_code_chunks_repo_id", "code_chunks", ["repo_id"])


def downgrade() -> None:
    op.drop_index("ix_code_chunks_repo_id", table_name="code_chunks")
    op.drop_table("code_chunks")
    op.drop_index("ix_symbols_name", table_name="symbols")
    op.drop_index("ix_symbols_repo_id", table_name="symbols")
    op.drop_table("symbols")
    op.drop_table("repos")
    op.drop_table("jobs")
