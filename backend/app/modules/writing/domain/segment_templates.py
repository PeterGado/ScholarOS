from dataclasses import dataclass

__all__ = ["SegmentTemplate", "SegmentTemplateEntry"]


@dataclass(frozen=True)
class SegmentTemplateEntry:
    """One row of a template - the same (name, instructions) shape WritingSegment itself
    takes, kept separate so a template entry can exist as plain data with no agent_id/
    segment_id, before it's ever applied to any real account.
    """

    name: str
    instructions: str


@dataclass(frozen=True)
class SegmentTemplate:
    """A guide's rules in the shape Writing Segments are created from.

    2026-12-04: this module used to *also* hold the FELC UNIMAS template as hard-coded
    Python data (2026-10-02), which made the same format exist twice once the guide
    catalogue shipped (`app.modules.guide`) - the catalogue's `felc-unimas-fyp1` seed and
    this constant could drift apart, and a department's format edited in one place would
    silently stay stale in the other. The data is gone: `ListSegmentTemplatesUseCase`
    (app.modules.writing.application.segment_templates) now builds a template from the
    guide catalogue, which is the single source. What remains here is only the shape the
    API has always returned, so `SegmentTemplateResponse` and its clients are unchanged.
    """

    template_id: str
    name: str
    description: str
    entries: tuple[SegmentTemplateEntry, ...]
