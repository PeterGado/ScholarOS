from dataclasses import dataclass

from app.modules.chapter.domain.exceptions import (
    EmptySectionContentError,
    GuideNotStoredError,
    SectionContentTooLongError,
)
from app.modules.guide.domain.entities import GuideDefinition

__all__ = [
    "MAX_SECTION_CHARACTERS",
    "ChapterSection",
    "ProjectChapter",
    "build_chapters",
]

MAX_SECTION_CHARACTERS = 40_000
"""A hard ceiling on one section's stored text - generous for a chapter section a guide asks
for (2 pages is roughly 5,000 characters) and far below a whole-document paste, so an accidental
whole-project upload into one section is rejected rather than stored."""


@dataclass
class ChapterSection:
    """One rule of the guide the chapter was created from, plus whatever text has been written
    for it. `content` is None until something is stored - the section exists from the moment the
    project starts, so progress is visible before any prose does.

    `instructions` is copied at creation time, not read live from the guide: the chapter is
    pinned to the guide version it started with, and copying the instructions is what makes that
    pin real for a section whose rule the department later edits.
    """

    rule_key: str
    name: str
    position: int
    instructions: str
    section_id: int | None = None
    chapter_id: int | None = None
    content: str | None = None

    @property
    def word_count(self) -> int:
        return len(self.content.split()) if self.content else 0


@dataclass
class ProjectChapter:
    """One chapter of a student's project (1, 2 or 3), pinned to the exact guide version it
    was created from - `guide_version_id` and `guide_version` together, so a later guide
    revision never changes the titles, rules or instructions of a chapter in progress.

    One complete Chapter 1-3 project is one credit (Pricing §2.1), which is why the chapters are
    created together, from one guide, and why applying a second guide to a project that already
    has chapters is refused rather than silently re-shaping them.
    """

    agent_id: int
    guide_version_id: int
    guide_slug: str
    guide_version: int
    chapter_number: int
    title: str
    sections: tuple[ChapterSection, ...] = ()
    chapter_id: int | None = None


def build_chapters(guide: GuideDefinition, *, agent_id: int) -> tuple[ProjectChapter, ...]:
    """Materialises chapters 1-3 with every section the guide defines, in order.

    Raises GuideNotStoredError when the definition was not read from the catalogue (no
    `guide_version_id`), because a chapter must pin to a real stored version: a seed object
    built in code has no row to pin to, and pinning to nothing would silently follow whatever
    the guide says later.
    """
    if guide.guide_version_id is None:
        raise GuideNotStoredError(slug=guide.slug)

    chapters = []
    for chapter_number, title in sorted(guide.chapter_titles):
        chapters.append(
            ProjectChapter(
                agent_id=agent_id,
                guide_version_id=guide.guide_version_id,
                guide_slug=guide.slug,
                guide_version=guide.version,
                chapter_number=chapter_number,
                title=title,
                sections=tuple(
                    ChapterSection(
                        rule_key=rule.rule_key,
                        name=rule.name,
                        position=rule.order,
                        instructions=rule.instructions,
                    )
                    for rule in guide.rules_for_chapter(chapter_number)
                ),
            )
        )
    return tuple(chapters)


def validate_section_content(content: str) -> str:
    """Normalises and bounds one stored section. Blank content is rejected rather than stored as
    "written" - a section with no words is not progress - and the ceiling keeps a whole-document
    paste from landing in one section.
    """
    cleaned = content.strip()
    if not cleaned:
        raise EmptySectionContentError()
    if len(cleaned) > MAX_SECTION_CHARACTERS:
        raise SectionContentTooLongError(limit=MAX_SECTION_CHARACTERS)
    return cleaned
