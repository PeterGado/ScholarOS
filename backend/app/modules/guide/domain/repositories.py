from typing import Protocol

from app.modules.guide.domain.entities import GuideDefinition

__all__ = ["GuideRepository"]


class GuideRepository(Protocol):
    """Storage seam for guide definitions. The application layer depends on this, never on
    SQLAlchemy (ADR-003), so a test can supply an in-memory implementation and the guides
    can later move to any store without touching a use case.
    """

    def list_latest(self) -> tuple[GuideDefinition, ...]:
        """Every guide at its highest version, ordered by name - what a project's guide
        chooser shows."""
        ...

    def list_latest_visible(self, *, user_id: int) -> tuple[GuideDefinition, ...]:
        """Every latest guide visible to one account, filtered by storage before definitions
        are loaded."""
        ...

    def get_latest(self, slug: str) -> GuideDefinition | None:
        """The highest version of one guide, or None when the slug is unknown."""
        ...

    def get_version(self, slug: str, version: int) -> GuideDefinition | None:
        """One exact version - what a project pins to, so a later guide revision never
        changes a chapter a student already generated."""
        ...

    def add(
        self, definition: GuideDefinition, *, created_by_user_id: int | None = None
    ) -> GuideDefinition:
        """Appends a version, owned by one account or (NULL) seeded for every account.
        Must raise DuplicateGuideVersionError rather than replace an existing version."""
        ...
