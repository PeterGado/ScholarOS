from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

__all__ = ["Guide", "GuideVersion"]


class Guide(Base):
    """One guide family (`apa7_business_social_sciences`), independent of any revision of
    itself - a revision is a `GuideVersion` row (Build Plan Slice 4's `guide` table).

    `created_by_user_id` is NULL for a seeded guide every account can choose, and set for a
    guide one account imported as JSON - so an import cannot silently redefine a seeded
    format, and an account cannot revise another account's import.
    """

    __tablename__ = "guide"

    guide_id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_nigerian: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(UTC), nullable=False
    )


class GuideVersion(Base):
    """One revision of a guide's rules, as data rather than a table per rule.

    `rules` and `chapter_titles` are JSON because a version is always read whole - the
    chapter builder loads every rule of a version at once, nothing queries "all rules with
    order 3 across guides" - and keeping them whole makes a version a single immutable row,
    which is what makes the append-only rule easy to enforce.

    `source` is `seed` for a version shipped in the code, `import` for one an account
    uploaded, so support can tell a default format from a locally-added one.
    """

    __tablename__ = "guide_version"
    __table_args__ = (
        UniqueConstraint("guide_id", "version", name="uq_guide_version_guide_id_version"),
    )

    guide_version_id: Mapped[int] = mapped_column(primary_key=True)
    guide_id: Mapped[int] = mapped_column(ForeignKey("guide.guide_id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    rules: Mapped[list] = mapped_column(JSON, nullable=False)
    chapter_titles: Mapped[list] = mapped_column(JSON, nullable=False)
    extra_chapter_titles: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="seed")
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(UTC), nullable=False
    )
