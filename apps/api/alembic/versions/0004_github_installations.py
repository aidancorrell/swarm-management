"""github_installations — link a GitHub App installation to a workspace

Revision ID: 0004_github_installations
Revises: 0003_secrets
Create Date: 2026-05-28

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_github_installations"
down_revision: str | Sequence[str] | None = "0003_secrets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "github_installations",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Text(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("github_installation_id", sa.Text(), nullable=False),
        sa.Column("account_login", sa.Text(), nullable=False),
        sa.Column("account_type", sa.Text(), nullable=False),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "workspace_id",
            "github_installation_id",
            name="uq_install_per_workspace",
        ),
    )
    op.create_index(
        "ix_github_installations_workspace_id",
        "github_installations",
        ["workspace_id"],
    )
    op.create_index(
        "ix_github_installations_github_installation_id",
        "github_installations",
        ["github_installation_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_github_installations_github_installation_id",
        table_name="github_installations",
    )
    op.drop_index(
        "ix_github_installations_workspace_id",
        table_name="github_installations",
    )
    op.drop_table("github_installations")
