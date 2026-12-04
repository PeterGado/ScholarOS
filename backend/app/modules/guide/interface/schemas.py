from typing import Any

from pydantic import BaseModel, Field

from app.modules.guide.application.guides import GuidePreview
from app.modules.guide.domain.entities import GuideDefinition

__all__ = [
    "GuideListResponse",
    "GuidePreviewResponse",
    "GuideSummaryResponse",
    "ImportGuideRequest",
]


class GuideSummaryResponse(BaseModel):
    slug: str
    name: str
    description: str
    version: int
    is_nigerian: bool
    source: str
    chapter_titles: list[list[Any]]
    rule_count: int

    @classmethod
    def from_domain(cls, guide: GuideDefinition) -> "GuideSummaryResponse":
        return cls(
            slug=guide.slug,
            name=guide.name,
            description=guide.description,
            version=guide.version,
            is_nigerian=guide.is_nigerian,
            source=guide.source,
            chapter_titles=[[number, title] for number, title in guide.chapter_titles],
            rule_count=len(guide.rules),
        )


class GuideListResponse(BaseModel):
    guides: list[GuideSummaryResponse]

    @classmethod
    def from_domain(cls, guides: tuple[GuideDefinition, ...]) -> "GuideListResponse":
        return cls(guides=[GuideSummaryResponse.from_domain(guide) for guide in guides])


class GuidePreviewRuleResponse(BaseModel):
    rule_key: str
    name: str
    order: int
    instructions: str


class GuidePreviewChapterResponse(BaseModel):
    chapter_number: int
    title: str
    rules: list[GuidePreviewRuleResponse]


class GuidePreviewResponse(BaseModel):
    """What the student or operator checks before generating: every rule the guide will
    apply, the chapters it will produce, and the note that this is our interpretation of a
    department format rather than the department's own rule.
    """

    slug: str
    name: str
    description: str
    version: int
    is_nigerian: bool
    source: str
    chapters: list[GuidePreviewChapterResponse]
    extra_chapter_titles: list[list[Any]]
    department_confirmation_note: str

    @classmethod
    def from_domain(cls, preview: GuidePreview) -> "GuidePreviewResponse":
        return cls(
            slug=preview.slug,
            name=preview.name,
            description=preview.description,
            version=preview.version,
            is_nigerian=preview.is_nigerian,
            source=preview.source,
            chapters=[
                GuidePreviewChapterResponse(
                    chapter_number=chapter.chapter_number,
                    title=chapter.title,
                    rules=[
                        GuidePreviewRuleResponse(
                            rule_key=rule.rule_key,
                            name=rule.name,
                            order=rule.order,
                            instructions=rule.instructions,
                        )
                        for rule in chapter.rules
                    ],
                )
                for chapter in preview.chapters
            ],
            extra_chapter_titles=[
                [number, title] for number, title in preview.extra_chapter_titles
            ],
            department_confirmation_note=preview.department_confirmation_note,
        )


class ImportGuideRequest(BaseModel):
    """The guide document itself, as exported JSON - sent as a field rather than as the raw
    request body so the API can keep rejecting unknown request shapes consistently (422 on a
    body that is not this object at all, a readable field error for one bad rule inside it).
    """

    guide: dict[str, Any] = Field(description="The guide definition to validate and store.")
