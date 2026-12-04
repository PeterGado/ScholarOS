class ChapterError(Exception):
    """Base class for this module's failures, so the interface layer can map them without
    importing each one individually."""


class GuideNotStoredError(ChapterError):
    """The guide definition has no stored version to pin a chapter to."""

    def __init__(self, slug: str) -> None:
        self.slug = slug
        super().__init__(f"Guide {slug!r} is not a stored guide version.")


class ProjectChaptersAlreadyExistError(ChapterError):
    """The account already started a Chapter 1-3 project. Applying a different guide now would
    re-shape chapters that may already contain stored text, so it is refused rather than
    silently overwritten.
    """

    def __init__(self, guide_slug: str) -> None:
        self.guide_slug = guide_slug
        super().__init__(
            f"This project already has chapters, pinned to guide {guide_slug!r}."
        )


class ChapterNotFoundError(ChapterError):
    def __init__(self, chapter_id: int) -> None:
        self.chapter_id = chapter_id
        super().__init__(f"No chapter {chapter_id} exists for this account.")


class ChapterSectionNotFoundError(ChapterError):
    def __init__(self, section_id: int) -> None:
        self.section_id = section_id
        super().__init__(f"No chapter section {section_id} exists for this account.")


class EmptySectionContentError(ChapterError):
    def __init__(self) -> None:
        super().__init__("Section content must not be blank.")


class SectionContentTooLongError(ChapterError):
    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"Section content must be at most {limit} characters.")
