class GuideError(Exception):
    """Base class for this module's own failures, so an interface layer can map them without
    importing each one individually."""


class InvalidGuideError(GuideError):
    """A guide definition is structurally unusable - raised at import time and mapped to 422,
    so a broken guide is rejected before it can reach a student's generation."""


class GuideNotFoundError(GuideError):
    def __init__(self, slug: str) -> None:
        self.slug = slug
        super().__init__(f"No guide with slug {slug!r} exists.")


class DuplicateGuideVersionError(GuideError):
    """The same guide slug and version already exist. Versions are append-only, so importing
    the same file twice must be a clear rejection, not a silent overwrite of the version a
    project may already have generated with."""

    def __init__(self, slug: str, version: int) -> None:
        self.slug = slug
        self.version = version
        super().__init__(f"Guide {slug!r} version {version} already exists.")
