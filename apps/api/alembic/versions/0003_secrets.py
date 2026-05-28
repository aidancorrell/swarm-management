"""secrets — per-workspace encrypted credential storage

Revision ID: 0003_secrets
Revises: 0002_multitenancy
Create Date: 2026-05-28

Adds the `secrets` table for storing provider API keys and GitHub
installation tokens scoped to a workspace. Ciphertext only — the
master key never lands here.

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_secrets"
down_revision: str | Sequence[str] | None = "0002_multitenancy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "secrets",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Text(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "workspace_id", "name", name="uq_secret_name_per_workspace"
        ),
    )
    op.create_index("ix_secrets_workspace_id", "secrets", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_secrets_workspace_id", table_name="secrets")
    op.drop_table("secrets")
