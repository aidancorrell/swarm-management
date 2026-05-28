"""multitenancy — users, orgs, memberships, workspaces + solo backfill

Revision ID: 0002_multitenancy
Revises: 0001_initial
Create Date: 2026-05-28

Adds the tenancy primitives (users, orgs, memberships, workspaces) and
the workspace_id FK on jobs/repos. Existing rows are backfilled to a
synthetic "solo" org + "solo-default" workspace so self-hosters on the
old single-tenant API keep working transparently when they upgrade.

"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0002_multitenancy"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SOLO_ORG_ID = "solo"
SOLO_WORKSPACE_ID = "solo-default"


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("github_id", sa.Text(), nullable=True, unique=True),
        sa.Column("github_login", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "orgs",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("slug", sa.Text(), nullable=False, unique=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "memberships",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "org_id",
            sa.Text(),
            sa.ForeignKey("orgs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "org_id", name="uq_membership"),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])
    op.create_index("ix_memberships_org_id", "memberships", ["org_id"])

    op.create_table(
        "workspaces",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column(
            "org_id",
            sa.Text(),
            sa.ForeignKey("orgs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workspaces_org_id", "workspaces", ["org_id"])

    # Seed the solo org + default workspace before adding NOT NULL FKs to
    # jobs/repos, so the backfill UPDATE has a valid target.
    now = datetime.now(UTC)
    op.bulk_insert(
        sa.table(
            "orgs",
            sa.column("id", sa.Text()),
            sa.column("slug", sa.Text()),
            sa.column("display_name", sa.Text()),
            sa.column("created_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": SOLO_ORG_ID,
                "slug": "solo",
                "display_name": "Solo",
                "created_at": now,
            }
        ],
    )
    op.bulk_insert(
        sa.table(
            "workspaces",
            sa.column("id", sa.Text()),
            sa.column("org_id", sa.Text()),
            sa.column("name", sa.Text()),
            sa.column("created_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": SOLO_WORKSPACE_ID,
                "org_id": SOLO_ORG_ID,
                "name": "default",
                "created_at": now,
            }
        ],
    )

    # Add workspace_id to jobs + repos. We add it nullable first, backfill,
    # then alter to NOT NULL — Postgres doesn't allow adding a NOT NULL
    # column without a default to an existing table on older versions.
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("workspace_id", sa.Text(), nullable=True))
    op.execute(
        f"UPDATE jobs SET workspace_id = '{SOLO_WORKSPACE_ID}' WHERE workspace_id IS NULL"
    )
    with op.batch_alter_table("jobs") as batch:
        batch.alter_column("workspace_id", nullable=False)
        batch.create_foreign_key(
            "fk_jobs_workspace",
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )
    op.create_index("ix_jobs_workspace_id", "jobs", ["workspace_id"])

    with op.batch_alter_table("repos") as batch:
        batch.add_column(sa.Column("workspace_id", sa.Text(), nullable=True))
    op.execute(
        f"UPDATE repos SET workspace_id = '{SOLO_WORKSPACE_ID}' WHERE workspace_id IS NULL"
    )
    with op.batch_alter_table("repos") as batch:
        batch.alter_column("workspace_id", nullable=False)
        batch.create_foreign_key(
            "fk_repos_workspace",
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )
    op.create_index("ix_repos_workspace_id", "repos", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_repos_workspace_id", table_name="repos")
    with op.batch_alter_table("repos") as batch:
        batch.drop_constraint("fk_repos_workspace", type_="foreignkey")
        batch.drop_column("workspace_id")

    op.drop_index("ix_jobs_workspace_id", table_name="jobs")
    with op.batch_alter_table("jobs") as batch:
        batch.drop_constraint("fk_jobs_workspace", type_="foreignkey")
        batch.drop_column("workspace_id")

    op.drop_index("ix_workspaces_org_id", table_name="workspaces")
    op.drop_table("workspaces")

    op.drop_index("ix_memberships_org_id", table_name="memberships")
    op.drop_index("ix_memberships_user_id", table_name="memberships")
    op.drop_table("memberships")

    op.drop_table("orgs")
    op.drop_table("users")
