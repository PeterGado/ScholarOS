from dataclasses import dataclass, field

from app.modules.guide.application.guides import list_visible_guides
from app.modules.guide.domain.entities import GuideDefinition
from app.modules.guide.domain.repositories import GuideRepository
from app.modules.writing.application.segments import CreateWritingSegmentUseCase
from app.modules.writing.domain.entities import WritingSegment
from app.modules.writing.domain.exceptions import (
    DuplicateWritingSegmentNameError,
    SegmentTemplateNotFoundError,
    TooManyWritingSegmentsError,
)
from app.modules.writing.domain.segment_templates import (
    SegmentTemplate,
    SegmentTemplateEntry,
)

__all__ = [
    "ApplySegmentTemplateResult",
    "ApplySegmentTemplateUseCase",
    "ListSegmentTemplatesUseCase",
]


def _to_template(guide: GuideDefinition) -> SegmentTemplate:
    """Projection, not a copy: a guide's rules in chapter order, then rule order - the exact
    order the old hard-coded FELC template listed them, so applying a template still
    creates the same sequence of segments it always did.
    """
    return SegmentTemplate(
        template_id=guide.slug,
        name=guide.name,
        description=guide.description,
        entries=tuple(
            SegmentTemplateEntry(name=rule.name, instructions=rule.instructions)
            for chapter_number, _ in sorted(guide.chapter_titles)
            for rule in guide.rules_for_chapter(chapter_number)
        ),
    )


class ListSegmentTemplatesUseCase:
    """Lists the guide catalogue as segment templates (2026-12-04).

    Single source: the FELC format used to be hard-coded here as well as seeded in the
    guide catalogue, so the two could drift. `template_id` is a guide slug, and a guide the
    caller imported is listed for the caller only - the same visibility the catalogue itself
    enforces.
    """

    def __init__(self, guide_repository: GuideRepository) -> None:
        self._guides = guide_repository

    def execute(self, *, user_id: int) -> tuple[SegmentTemplate, ...]:
        return tuple(
            _to_template(guide)
            for guide in list_visible_guides(self._guides, user_id=user_id)
        )


@dataclass
class ApplySegmentTemplateResult:
    """What actually happened applying a template - not just "succeeded", since a template can
    be applied more than once (e.g. after a workspace reset, or by a user who already created
    some of the same-named segments themselves) and a caller needs to tell a fresh segment from
    one that was already there.
    """

    created: list[WritingSegment] = field(default_factory=list)
    skipped_existing: list[str] = field(default_factory=list)
    limit_reached: bool = False


class ApplySegmentTemplateUseCase:
    """Creates the Writing Segments a guide defines, on the caller's own Agent.

    Composes CreateWritingSegmentUseCase rather than duplicating its validation,
    duplicate-name, and segment-cap logic - the only thing this use case adds is tolerance:
    applying a template is expected to be re-runnable (after a reset, or on top of segments the
    user already created by hand), so a per-entry DuplicateWritingSegmentNameError is caught and
    the entry is reported as skipped instead of aborting the whole batch.
    """

    def __init__(
        self,
        create_segment_use_case: CreateWritingSegmentUseCase,
        guide_repository: GuideRepository,
    ) -> None:
        self._create_segment = create_segment_use_case
        self._guides = guide_repository

    def execute(self, *, user_id: int, template_id: str) -> ApplySegmentTemplateResult:
        template = next(
            (
                template
                for template in (
                    _to_template(guide)
                    for guide in list_visible_guides(self._guides, user_id=user_id)
                )
                if template.template_id == template_id
            ),
            None,
        )
        if template is None:
            raise SegmentTemplateNotFoundError(template_id=template_id)

        result = ApplySegmentTemplateResult()
        for entry in template.entries:
            try:
                segment = self._create_segment.execute(
                    user_id=user_id, name=entry.name, instructions=entry.instructions
                )
                result.created.append(segment)
            except DuplicateWritingSegmentNameError:
                result.skipped_existing.append(entry.name)
            except TooManyWritingSegmentsError:
                # Stop, don't fail the whole call - whatever was created before the cap was hit
                # is still real and should be reported, not rolled back.
                result.limit_reached = True
                break
        return result
