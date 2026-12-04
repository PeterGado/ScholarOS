"""Add project_chapter and chapter_section tables (Build Plan Slice 4).

Additive only: two new tables. `project_chapter.guide_version_id` is the pin - a chapter points
at the exact guide version it was created from, so a later revision of the same guide cannot
change a chapter in progress. `guide_slug`/`guide_version` are stored beside the FK so the pin is
readable in the row without a join.

Revision ID: d1e7b34c5a09
Revises: c4f9a71e2d63
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.database.migration_helpers import create_table_if_missing

revision: str = "d1e7b34c5a09"
down_revision: str | Sequence[str] | None = "c4f9a71e2d63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Idempotent, same recovery path every revision since 2026-11-06 needs."""
    create_table_if_missing(
        "project_chapter",
        sa.Column("chapter_id", sa.Integer(), primary_key=True),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("guide_version_id", sa.Integer(), nullable=False),
        sa.Column("guide_slug", sa.String(length=120), nullable=False),
        sa.Column("guide_version", sa.Integer(), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.agent_id"]),
        sa.ForeignKeyConstraint(
            ["guide_version_id"], ["guide_version.guide_version_id"]
        ),
        sa.UniqueConstraint(
            "agent_id", "chapter_number", name="uq_project_chapter_agent_id_chapter_number"
        ),
    )

    create_table_if_missing(
        "chapter_section",
        sa.Column("section_id", sa.Integer(), primary_key=True),
        sa.Column("chapter_id", sa.Integer(), nullable=False),
        sa.Column("rule_key", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["chapter_id"], ["project_chapter.chapter_id"]),
        sa.UniqueConstraint(
            "chapter_id", "rule_key", name="uq_chapter_section_chapter_id_rule_key"
        ),
    )


def downgrade() -> None:
    op.drop_table("chapter_section")
    op.drop_table("project_chapter")
