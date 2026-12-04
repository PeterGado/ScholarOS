import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.agent.domain.entities import Agent
from app.modules.agent.domain.exceptions import AgentNotFoundForUserError
from app.modules.agent.domain.repositories import AgentRepository
from app.modules.chapter.application.chapters import (
    ListProjectChaptersUseCase,
    SaveSectionContentUseCase,
    StartProjectChaptersUseCase,
)
from app.modules.chapter.domain.entities import MAX_SECTION_CHARACTERS, ProjectChapter
from app.modules.chapter.domain.exceptions import (
    ChapterSectionNotFoundError,
    EmptySectionContentError,
    GuideNotStoredError,
    ProjectChaptersAlreadyExistError,
    SectionContentTooLongError,
)
from app.modules.chapter.domain.repositories import ProjectChapterRepository
from app.modules.guide.domain.entities import GuideDefinition, GuideRule
from app.modules.guide.domain.exceptions import GuideNotFoundError
from app.modules.guide.domain.repositories import GuideRepository

USER_ID = 1
AGENT_ID = 1


class FakeAgentRepository(AgentRepository):
    def __init__(self, agents: dict[int, Agent] | None = None):
        self._agents = (
            agents
            if agents is not None
            else {AGENT_ID: Agent(user_id=USER_ID, agent_id=AGENT_ID)}
        )

    def get_by_user_id(self, user_id):
        return next((a for a in self._agents.values() if a.user_id == user_id), None)

    def get_by_id(self, agent_id):
        return self._agents.get(agent_id)

    def add(self, agent):
        raise NotImplementedError


class FakeGuideRepository(GuideRepository):
    def __init__(self, guides: list[GuideDefinition] | None = None):
        self._guides = guides or []

    def list_latest(self):
        return tuple(self._guides)

    def list_latest_visible(self, *, user_id):
        return tuple(
            guide
            for guide in self._guides
            if guide.created_by_user_id is None or guide.created_by_user_id == user_id
        )

    def get_latest(self, slug):
        return next((g for g in self._guides if g.slug == slug), None)

    def get_version(self, slug, version):
        return next(
            (g for g in self._guides if g.slug == slug and g.version == version), None
        )

    def add(self, definition, *, created_by_user_id=None):
        self._guides.append(definition)
        return definition


class FakeProjectChapterRepository(ProjectChapterRepository):
    def __init__(self):
        self._next_chapter_id = 1
        self._next_section_id = 1
        self.chapters: list[ProjectChapter] = []

    def list_by_agent_id(self, agent_id):
        return tuple(c for c in self.chapters if c.agent_id == agent_id)

    def get_by_agent_id_and_number(self, agent_id, chapter_number):
        return next(
            (
                c
                for c in self.chapters
                if c.agent_id == agent_id and c.chapter_number == chapter_number
            ),
            None,
        )

    def get_section(self, section_id):
        for chapter in self.chapters:
            for section in chapter.sections:
                if section.section_id == section_id:
                    return chapter, section
        return None

    def add_all(self, chapters):
        for chapter in chapters:
            chapter.chapter_id = self._next_chapter_id
            self._next_chapter_id += 1
            for section in chapter.sections:
                section.section_id = self._next_section_id
                section.chapter_id = chapter.chapter_id
                self._next_section_id += 1
            self.chapters.append(chapter)
        return chapters

    def save_section_content(self, section_id, *, content, updated_at):
        for chapter in self.chapters:
            for section in chapter.sections:
                if section.section_id == section_id:
                    section.content = content
                    return section
        raise AssertionError("section not found")


class FakeUnitOfWork:
    def __init__(self):
        self.committed = False
        self.rolled_back = False

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def _guide(*, version_id: int | None = 7, owner: int | None = None, slug: str = "test_guide"):
    return GuideDefinition(
        slug=slug,
        name="Test guide",
        description="A guide used by tests.",
        version=3,
        rules=(
            GuideRule("ch1.background", 1, "Ch1: Background", "Write the background.", 1),
            GuideRule("ch2.review", 2, "Ch2: Review", "Write the review.", 1),
            GuideRule("ch3.method", 3, "Ch3: Method", "Write the method.", 1),
        ),
        chapter_titles=((1, "Chapter 1: Introduction"), (2, "Chapter 2: Review"), (3, "Chapter 3: Method")),
        guide_version_id=version_id,
        created_by_user_id=owner,
    )


def _start_use_case(guides=None, agents=None, chapters=None):
    chapters = chapters or FakeProjectChapterRepository()
    use_case = StartProjectChaptersUseCase(
        chapters,
        agents or FakeAgentRepository(),
        guides or FakeGuideRepository([_guide()]),
        FakeUnitOfWork(),
    )
    return use_case, chapters


def test_starting_creates_three_chapters_pinned_to_the_guide_version():
    use_case, _ = _start_use_case()

    chapters = use_case.execute(user_id=USER_ID, guide_slug="test_guide")

    assert [chapter.chapter_number for chapter in chapters] == [1, 2, 3]
    assert {chapter.guide_version_id for chapter in chapters} == {7}
    assert {chapter.guide_version for chapter in chapters} == {3}
    assert chapters[0].title == "Chapter 1: Introduction"
    assert [section.rule_key for section in chapters[0].sections] == ["ch1.background"]
    assert chapters[0].sections[0].content is None


def test_starting_twice_refuses_to_reshape_the_project():
    use_case, _ = _start_use_case()
    use_case.execute(user_id=USER_ID, guide_slug="test_guide")

    with pytest.raises(ProjectChaptersAlreadyExistError, match="already has chapters"):
        use_case.execute(user_id=USER_ID, guide_slug="test_guide")


def test_concurrent_chapter_start_returns_conflict_after_rolling_back():
    class ConcurrentStartRepository(FakeProjectChapterRepository):
        def add_all(self, chapters):
            self.chapters.extend(chapters)
            raise IntegrityError(
                "INSERT INTO project_chapter", (), Exception("duplicate chapter")
            )

    chapters = ConcurrentStartRepository()
    uow = FakeUnitOfWork()
    use_case = StartProjectChaptersUseCase(
        chapters,
        FakeAgentRepository(),
        FakeGuideRepository([_guide()]),
        uow,
    )

    with pytest.raises(ProjectChaptersAlreadyExistError):
        use_case.execute(user_id=USER_ID, guide_slug="test_guide")

    assert uow.rolled_back


def test_starting_with_an_unknown_guide_raises_guide_not_found():
    use_case, _ = _start_use_case()

    with pytest.raises(GuideNotFoundError):
        use_case.execute(user_id=USER_ID, guide_slug="not-a-guide")


def test_starting_without_a_stored_version_is_refused():
    use_case, _ = _start_use_case(guides=FakeGuideRepository([_guide(version_id=None)]))

    with pytest.raises(GuideNotStoredError):
        use_case.execute(user_id=USER_ID, guide_slug="test_guide")


def test_starting_another_accounts_guide_is_refused():
    use_case, _ = _start_use_case(guides=FakeGuideRepository([_guide(owner=2)]))

    with pytest.raises(GuideNotFoundError):
        use_case.execute(user_id=USER_ID, guide_slug="test_guide")


def test_starting_without_an_agent_raises_agent_not_found():
    use_case, _ = _start_use_case(agents=FakeAgentRepository(agents={}))

    with pytest.raises(AgentNotFoundForUserError):
        use_case.execute(user_id=USER_ID, guide_slug="test_guide")


def test_listing_returns_the_outline_with_word_counts():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[0].sections[0]
    chapters.save_section_content(
        section.section_id, content="Two words", updated_at=None
    )

    listed = ListProjectChaptersUseCase(chapters, FakeAgentRepository()).execute(
        user_id=USER_ID
    )

    assert [chapter.chapter_number for chapter in listed] == [1, 2, 3]
    assert listed[0].sections[0].word_count == 2


def test_saving_section_content_stores_under_its_chapter():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[1].sections[0]

    saved = SaveSectionContentUseCase(chapters, FakeAgentRepository(), FakeUnitOfWork()).execute(
        user_id=USER_ID, section_id=section.section_id, content="  A stored section.  "
    )

    assert saved.content == "A stored section."
    assert saved.word_count == 3
    assert chapters.chapters[1].sections[0].content == "A stored section."


def test_blank_section_content_is_rejected():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[0].sections[0]

    with pytest.raises(EmptySectionContentError):
        SaveSectionContentUseCase(chapters, FakeAgentRepository(), FakeUnitOfWork()).execute(
            user_id=USER_ID, section_id=section.section_id, content="   \n  "
        )


def test_oversized_section_content_is_rejected():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[0].sections[0]

    with pytest.raises(SectionContentTooLongError):
        SaveSectionContentUseCase(chapters, FakeAgentRepository(), FakeUnitOfWork()).execute(
            user_id=USER_ID,
            section_id=section.section_id,
            content="x" * (MAX_SECTION_CHARACTERS + 1),
        )


def test_another_accounts_section_is_not_found():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[0].sections[0]

    with pytest.raises(ChapterSectionNotFoundError):
        SaveSectionContentUseCase(
            chapters, FakeAgentRepository(agents={2: Agent(user_id=2, agent_id=2)}), FakeUnitOfWork()
        ).execute(user_id=2, section_id=section.section_id, content="Someone else's text.")


def test_saving_does_not_change_the_rules_a_section_was_created_with():
    start, chapters = _start_use_case()
    start.execute(user_id=USER_ID, guide_slug="test_guide")
    section = chapters.chapters[0].sections[0]

    saved = SaveSectionContentUseCase(chapters, FakeAgentRepository(), FakeUnitOfWork()).execute(
        user_id=USER_ID, section_id=section.section_id, content="New text."
    )

    assert saved.name == "Ch1: Background"
    assert saved.instructions == "Write the background."
    assert saved.position == 1
