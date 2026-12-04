from datetime import datetime
from typing import Protocol

from app.modules.chapter.domain.entities import ChapterSection, ProjectChapter

__all__ = ["ProjectChapterRepository"]


class ProjectChapterRepository(Protocol):
    def list_by_agent_id(self, agent_id: int) -> tuple[ProjectChapter, ...]:
        """Every chapter of one agent's project, in chapter order, with its sections in
        order - what the student's outline shows."""
        ...

    def get_by_agent_id_and_number(
        self, agent_id: int, chapter_number: int
    ) -> ProjectChapter | None:
        """One chapter, or None - used to tell "already started" from "fresh"."""
        ...

    def get_section(self, section_id: int) -> tuple[ProjectChapter, ChapterSection] | None:
        """One section with the chapter that owns it, so a caller can check ownership before
        writing to it."""
        ...

    def add_all(self, chapters: tuple[ProjectChapter, ...]) -> tuple[ProjectChapter, ...]:
        """Stores chapters and their sections atomically, in one transaction."""
        ...

    def save_section_content(
        self, section_id: int, *, content: str, updated_at: datetime
    ) -> ChapterSection:
        """Stores one section's text - the only mutation a section allows; its rules,
        instructions and pin never change."""
        ...
