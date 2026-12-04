from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

__all__ = ["ChapterSection", "ProjectChapter"]


class ProjectChapter(Base):
    """One chapter of a student's project, pinned to the guide version it was created from
    (`guide_version.guide_version_id`), not to the guide family - so a later revision of the
    same guide never changes this chapter's titles, rules or instructions.

    `guide_slug`/`guide_version` are stored beside the FK deliberately: they make the pin
    readable in a row (and in a support conversation) without a join, and they are immutable
    once written, so they can never disagree with the FK they describe.
    """

    __tablename__ = "project_chapter"
    __table_args__ = (
        UniqueConstraint(
            "agent_id", "chapter_number", name="uq_project_chapter_agent_id_chapter_number"
        ),
    )

    chapter_id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.agent_id"), nullable=False)
    guide_version_id: Mapped[int] = mapped_column(
        ForeignKey("guide_version.guide_version_id"), nullable=False
    )
    guide_slug: Mapped[str] = mapped_column(String(120), nullable=False)
    guide_version: Mapped[int] = mapped_column(Integer, nullable=False)
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(UTC), nullable=False
    )


class ChapterSection(Base):
    """One section of a chapter: the guide rule it came from (copied `name`/`instructions`,
    plus its `rule_key`), and the text written for it (`content`).

    `content` is nullable because the section exists from the moment the project starts - that is
    what makes progress visible before any prose does. `updated_at` is null until content is
    first stored, so "written" and "not written" are distinguishable without a status enum.
    """

    __tablename__ = "chapter_section"
    __table_args__ = (
        UniqueConstraint("chapter_id", "rule_key", name="uq_chapter_section_chapter_id_rule_key"),
    )

    section_id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("project_chapter.chapter_id"), nullable=False
    )
    rule_key: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(nullable=True)
