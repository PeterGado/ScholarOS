from pydantic import BaseModel

from app.modules.chapter.domain.entities import ChapterSection, ProjectChapter

__all__ = [
    "ChapterListResponse",
    "ChapterResponse",
    "ChapterSectionResponse",
    "SaveSectionContentRequest",
    "StartProjectChaptersRequest",
]


class ChapterSectionResponse(BaseModel):
    section_id: int
    chapter_id: int
    rule_key: str
    name: str
    position: int
    instructions: str
    content: str | None
    word_count: int

    @classmethod
    def from_domain(cls, section: ChapterSection) -> "ChapterSectionResponse":
        return cls(
            section_id=section.section_id or 0,
            chapter_id=section.chapter_id or 0,
            rule_key=section.rule_key,
            name=section.name,
            position=section.position,
            instructions=section.instructions,
            content=section.content,
            word_count=section.word_count,
        )


class ChapterResponse(BaseModel):
    """One chapter with its sections. `guide_slug`/`guide_version` are the pin: the exact
    guide version this chapter was created from, not whichever version exists today.
    """

    chapter_id: int
    chapter_number: int
    title: str
    guide_slug: str
    guide_version: int
    sections: list[ChapterSectionResponse]

    @classmethod
    def from_domain(cls, chapter: ProjectChapter) -> "ChapterResponse":
        return cls(
            chapter_id=chapter.chapter_id or 0,
            chapter_number=chapter.chapter_number,
            title=chapter.title,
            guide_slug=chapter.guide_slug,
            guide_version=chapter.guide_version,
            sections=[
                ChapterSectionResponse.from_domain(section) for section in chapter.sections
            ],
        )


class ChapterListResponse(BaseModel):
    chapters: list[ChapterResponse]

    @classmethod
    def from_domain(cls, chapters: tuple[ProjectChapter, ...]) -> "ChapterListResponse":
        return cls(chapters=[ChapterResponse.from_domain(chapter) for chapter in chapters])


class StartProjectChaptersRequest(BaseModel):
    """The guide the student chose. It is pinned to its current version - a later revision of
    the same guide never changes these chapters.
    """

    guide_slug: str


class SaveSectionContentRequest(BaseModel):
    """The text written for one section. Validated in the domain, not here, so a blank or
    oversized section reports the same `error_type` as every other domain rejection rather than
    Pydantic's own validation shape.
    """

    content: str
