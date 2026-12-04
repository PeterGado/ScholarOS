from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app.core.unit_of_work import UnitOfWork
from app.modules.agent.domain.exceptions import AgentNotFoundForUserError
from app.modules.agent.domain.repositories import AgentRepository
from app.modules.chapter.domain.entities import (
    ProjectChapter,
    build_chapters,
    validate_section_content,
)
from app.modules.chapter.domain.exceptions import (
    ChapterSectionNotFoundError,
    ProjectChaptersAlreadyExistError,
)
from app.modules.chapter.domain.repositories import ProjectChapterRepository
from app.modules.guide.domain.exceptions import GuideNotFoundError
from app.modules.guide.domain.repositories import GuideRepository

__all__ = [
    "ListProjectChaptersUseCase",
    "SaveSectionContentUseCase",
    "StartProjectChaptersUseCase",
]


class StartProjectChaptersUseCase:
    """Creates the account's Chapter 1-3 structure from one guide version, pinned to it.

    Refuses a second guide: if the project already has chapters, applying another format would
    silently re-shape (or abandon) text the student has already written into them, so the caller
    has to decide explicitly, not the API. Retrying with the same guide is also refused - the
    chapters already exist, and returning them unchanged would hide a re-apply that did nothing.
    """

    def __init__(
        self,
        chapters: ProjectChapterRepository,
        agents: AgentRepository,
        guides: GuideRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._chapters = chapters
        self._agents = agents
        self._guides = guides
        self._uow = unit_of_work

    def execute(self, *, user_id: int, guide_slug: str) -> tuple[ProjectChapter, ...]:
        agent = self._agents.get_by_user_id(user_id)
        if agent is None:
            raise AgentNotFoundForUserError(user_id=user_id)
        agent_id = agent.agent_id
        assert agent_id is not None, "a stored Agent always has an agent_id"

        existing = self._chapters.list_by_agent_id(agent_id)
        if existing:
            raise ProjectChaptersAlreadyExistError(guide_slug=existing[0].guide_slug)

        guide = self._guides.get_latest(guide_slug)
        if guide is None or (
            guide.created_by_user_id is not None and guide.created_by_user_id != user_id
        ):
            raise GuideNotFoundError(slug=guide_slug)

        chapters = build_chapters(guide, agent_id=agent_id)
        try:
            stored = self._chapters.add_all(chapters)
            self._uow.commit()
        except IntegrityError:
            self._uow.rollback()
            existing = self._chapters.list_by_agent_id(agent_id)
            if existing:
                raise ProjectChaptersAlreadyExistError(
                    guide_slug=existing[0].guide_slug
                ) from None
            raise
        except Exception:
            self._uow.rollback()
            raise
        return stored


class ListProjectChaptersUseCase:
    """The account's chapter outline, with each section's stored text and word count - what
    makes progress visible, instead of it being scattered across chat history.
    """

    def __init__(
        self, chapters: ProjectChapterRepository, agents: AgentRepository
    ) -> None:
        self._chapters = chapters
        self._agents = agents

    def execute(self, *, user_id: int) -> tuple[ProjectChapter, ...]:
        agent = self._agents.get_by_user_id(user_id)
        if agent is None:
            raise AgentNotFoundForUserError(user_id=user_id)
        assert agent.agent_id is not None, "a stored Agent always has an agent_id"
        return self._chapters.list_by_agent_id(agent.agent_id)


class SaveSectionContentUseCase:
    """Stores the text written for one section, under its own chapter.

    Ownership is checked through the section's chapter, and a section belonging to another
    account is indistinguishable from one that does not exist - the same non-enumeration rule
    every other ownership check in this codebase follows.
    """

    def __init__(
        self,
        chapters: ProjectChapterRepository,
        agents: AgentRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._chapters = chapters
        self._agents = agents
        self._uow = unit_of_work

    def execute(self, *, user_id: int, section_id: int, content: str):
        agent = self._agents.get_by_user_id(user_id)
        if agent is None:
            raise AgentNotFoundForUserError(user_id=user_id)

        found = self._chapters.get_section(section_id)
        if found is None:
            raise ChapterSectionNotFoundError(section_id=section_id)
        chapter, section = found
        if chapter.agent_id != agent.agent_id:
            raise ChapterSectionNotFoundError(section_id=section_id)

        cleaned = validate_section_content(content)
        try:
            saved = self._chapters.save_section_content(
                section.section_id or section_id,
                content=cleaned,
                updated_at=datetime.now(UTC),
            )
            self._uow.commit()
        except Exception:
            self._uow.rollback()
            raise
        return saved
