from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.chapter.domain.entities import ChapterSection, ProjectChapter
from app.modules.chapter.domain.repositories import ProjectChapterRepository
from app.modules.chapter.infrastructure.models import (
    ChapterSection as ChapterSectionModel,
)
from app.modules.chapter.infrastructure.models import (
    ProjectChapter as ProjectChapterModel,
)

__all__ = ["SqlAlchemyProjectChapterRepository"]


def _to_section(model: ChapterSectionModel) -> ChapterSection:
    return ChapterSection(
        rule_key=model.rule_key,
        name=model.name,
        position=model.position,
        instructions=model.instructions,
        section_id=model.section_id,
        chapter_id=model.chapter_id,
        content=model.content,
    )


def _to_chapter(model: ProjectChapterModel, sections: list[ChapterSectionModel]) -> ProjectChapter:
    return ProjectChapter(
        agent_id=model.agent_id,
        guide_version_id=model.guide_version_id,
        guide_slug=model.guide_slug,
        guide_version=model.guide_version,
        chapter_number=model.chapter_number,
        title=model.title,
        sections=tuple(_to_section(section) for section in sections),
        chapter_id=model.chapter_id,
    )


class SqlAlchemyProjectChapterRepository(ProjectChapterRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_by_agent_id(self, agent_id: int) -> tuple[ProjectChapter, ...]:
        chapters = self._session.scalars(
            select(ProjectChapterModel)
            .where(ProjectChapterModel.agent_id == agent_id)
            .order_by(ProjectChapterModel.chapter_number)
        ).all()
        return tuple(
            _to_chapter(chapter, self._sections_of(chapter.chapter_id))
            for chapter in chapters
        )

    def get_by_agent_id_and_number(
        self, agent_id: int, chapter_number: int
    ) -> ProjectChapter | None:
        chapter = self._session.scalar(
            select(ProjectChapterModel).where(
                ProjectChapterModel.agent_id == agent_id,
                ProjectChapterModel.chapter_number == chapter_number,
            )
        )
        if chapter is None:
            return None
        return _to_chapter(chapter, self._sections_of(chapter.chapter_id))

    def get_section(self, section_id: int) -> tuple[ProjectChapter, ChapterSection] | None:
        section = self._session.get(ChapterSectionModel, section_id)
        if section is None:
            return None
        chapter = self._session.get(ProjectChapterModel, section.chapter_id)
        if chapter is None:
            return None
        return _to_chapter(chapter, [section]), _to_section(section)

    def add_all(self, chapters: tuple[ProjectChapter, ...]) -> tuple[ProjectChapter, ...]:
        """Stores chapters and sections in one flush, so a failure part-way leaves nothing
        half-created: the caller's unit of work commits the whole batch or none of it.
        """
        stored: list[ProjectChapter] = []
        for chapter in chapters:
            chapter_model = ProjectChapterModel(
                agent_id=chapter.agent_id,
                guide_version_id=chapter.guide_version_id,
                guide_slug=chapter.guide_slug,
                guide_version=chapter.guide_version,
                chapter_number=chapter.chapter_number,
                title=chapter.title,
            )
            self._session.add(chapter_model)
            self._session.flush()

            section_models = [
                ChapterSectionModel(
                    chapter_id=chapter_model.chapter_id,
                    rule_key=section.rule_key,
                    name=section.name,
                    position=section.position,
                    instructions=section.instructions,
                )
                for section in chapter.sections
            ]
            self._session.add_all(section_models)
            self._session.flush()
            stored.append(_to_chapter(chapter_model, section_models))
        return tuple(stored)

    def save_section_content(
        self, section_id: int, *, content: str, updated_at: datetime
    ) -> ChapterSection:
        section = self._session.get(ChapterSectionModel, section_id)
        if section is None:
            raise LookupError(f"No chapter_section row {section_id}")
        section.content = content
        section.updated_at = updated_at
        self._session.flush()
        return _to_section(section)

    def _sections_of(self, chapter_id: int) -> list[ChapterSectionModel]:
        return list(
            self._session.scalars(
                select(ChapterSectionModel)
                .where(ChapterSectionModel.chapter_id == chapter_id)
                .order_by(ChapterSectionModel.position)
            ).all()
        )
