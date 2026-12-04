"""Add guide and guide_version tables (Build Plan Slice 4).

Additive only: two new tables, no column on any existing table. A guide's rules live in one
JSON column on the version row because a version is always read whole - the chapter builder
loads every rule of one version at once - which also makes "a version is immutable" a property
of a single row rather than of a fan-out of rule rows.

Revision ID: c4f9a71e2d63
Revises: 0d3469b21177
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.database.migration_helpers import create_table_if_missing

revision: str = "c4f9a71e2d63"
down_revision: str | None = "0d3469b21177"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Idempotent (2026-12-04): guarded so this revision can also adopt a database that
    `create_all()` bootstrapped, the same recovery path every revision since 2026-11-06 needs.
    """
    create_table_if_missing(
        "guide",
        sa.Column("guide_id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_nigerian", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.user_id"]),
        sa.UniqueConstraint("slug", name="uq_guide_slug"),
    )

    create_table_if_missing(
        "guide_version",
        sa.Column("guide_version_id", sa.Integer(), primary_key=True),
        sa.Column("guide_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("rules", sa.JSON(), nullable=False),
        sa.Column("chapter_titles", sa.JSON(), nullable=False),
        sa.Column("extra_chapter_titles", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["guide_id"], ["guide.guide_id"]),
        sa.UniqueConstraint("guide_id", "version", name="uq_guide_version_guide_id_version"),
    )


def downgrade() -> None:
    op.drop_table("guide_version")
    op.drop_table("guide")
