from dataclasses import dataclass
from typing import Any

from app.core.unit_of_work import UnitOfWork
from app.modules.guide.domain.entities import (
    GuideDefinition,
    GuideRule,
    validate_definition,
)
from app.modules.guide.domain.exceptions import (
    DuplicateGuideVersionError,
    GuideNotFoundError,
    InvalidGuideError,
)
from app.modules.guide.domain.repositories import GuideRepository
from app.modules.guide.domain.seeds import (
    DEPARTMENT_CONFIRMATION_NOTE,
    SEEDED_GUIDES,
)

__all__ = [
    "GuidePreview",
    "GuidePreviewChapter",
    "GuidePreviewRule",
    "ImportGuideUseCase",
    "ListGuidesUseCase",
    "PreviewGuideUseCase",
    "SeedGuidesUseCase",
    "build_definition_from_payload",
    "list_visible_guides",
]


@dataclass(frozen=True)
class GuidePreviewRule:
    rule_key: str
    name: str
    order: int
    instructions: str


@dataclass(frozen=True)
class GuidePreviewChapter:
    chapter_number: int
    title: str
    rules: tuple[GuidePreviewRule, ...]


@dataclass(frozen=True)
class GuidePreview:
    """What the operator or the student sees before generating with a guide: the chapter
    titles, the ordered rules, and the note that this is our interpretation rather than a
    department's official rule. Never generates anything, so an invalid guide costs nothing to
    catch.
    """

    slug: str
    name: str
    description: str
    version: int
    is_nigerian: bool
    source: str
    chapters: tuple[GuidePreviewChapter, ...]
    extra_chapter_titles: tuple[tuple[int, str], ...]
    department_confirmation_note: str


def list_visible_guides(
    repository: GuideRepository, *, user_id: int
) -> tuple[GuideDefinition, ...]:
    """Seeded guides plus this account's own imports - never another account's import, so an
    imported format cannot be chosen by someone it does not belong to.
    """
    return repository.list_latest_visible(user_id=user_id)


class ListGuidesUseCase:
    def __init__(self, repository: GuideRepository) -> None:
        self._repository = repository

    def execute(self, *, user_id: int) -> tuple[GuideDefinition, ...]:
        return list_visible_guides(self._repository, user_id=user_id)


class PreviewGuideUseCase:
    def __init__(self, repository: GuideRepository) -> None:
        self._repository = repository

    def execute(self, *, user_id: int, slug: str) -> GuidePreview:
        guide = self._repository.get_latest(slug)
        if guide is None or (
            guide.created_by_user_id is not None and guide.created_by_user_id != user_id
        ):
            raise GuideNotFoundError(slug=slug)

        chapters = []
        for chapter_number, title in sorted(guide.chapter_titles):
            chapters.append(
                GuidePreviewChapter(
                    chapter_number=chapter_number,
                    title=title,
                    rules=tuple(
                        GuidePreviewRule(
                            rule_key=rule.rule_key,
                            name=rule.name,
                            order=rule.order,
                            instructions=rule.instructions,
                        )
                        for rule in guide.rules_for_chapter(chapter_number)
                    ),
                )
            )
        return GuidePreview(
            slug=guide.slug,
            name=guide.name,
            description=guide.description,
            version=guide.version,
            is_nigerian=guide.is_nigerian,
            source=guide.source,
            chapters=tuple(chapters),
            extra_chapter_titles=guide.extra_chapter_titles,
            department_confirmation_note=DEPARTMENT_CONFIRMATION_NOTE,
        )


def build_definition_from_payload(payload: dict[str, Any], *, source: str) -> GuideDefinition:
    """Turns an imported JSON document into a definition, rejecting anything unusable with a
    readable reason naming the offending field - the import-time half of Slice 4's acceptance
    ("an invalid guide is rejected at import with a readable error").

    Every message names the field and the reason, because the operator's next action is to fix
    that field, not to read a stack trace.
    """
    slug = payload.get("slug")
    if not isinstance(slug, str) or not slug.strip():
        raise InvalidGuideError("slug is required and must be a non-blank string")
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise InvalidGuideError(f"guide {slug!r}: name is required")
    description = payload.get("description")
    if not isinstance(description, str) or not description.strip():
        raise InvalidGuideError(f"guide {slug!r}: description is required")
    version = payload.get("version", 1)
    if not isinstance(version, int) or isinstance(version, bool):
        raise InvalidGuideError(f"guide {slug!r}: version must be an integer")

    is_nigerian = payload.get("is_nigerian", True)
    if not isinstance(is_nigerian, bool):
        raise InvalidGuideError(f"guide {slug!r}: is_nigerian must be true or false")

    chapter_titles = _parse_titles(payload.get("chapter_titles"), slug, field="chapter_titles")
    extra_chapter_titles = _parse_titles(
        payload.get("extra_chapter_titles", []), slug, field="extra_chapter_titles"
    )

    raw_rules = payload.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise InvalidGuideError(f"guide {slug!r}: rules must be a non-empty list")

    rules = []
    seen_keys: set[str] = set()
    for index, item in enumerate(raw_rules, start=1):
        if not isinstance(item, dict):
            raise InvalidGuideError(f"guide {slug!r}: rule {index} must be an object")
        rule_key = item.get("rule_key")
        rule_name = item.get("name")
        instructions = item.get("instructions")
        chapter_number = item.get("chapter_number")
        order = item.get("order", index)
        if not isinstance(rule_key, str) or not rule_key.strip():
            raise InvalidGuideError(f"guide {slug!r}: rule {index} needs a rule_key")
        if rule_key in seen_keys:
            raise InvalidGuideError(f"guide {slug!r}: duplicate rule_key {rule_key!r}")
        seen_keys.add(rule_key)
        if not isinstance(chapter_number, int) or isinstance(chapter_number, bool):
            raise InvalidGuideError(
                f"guide {slug!r}: rule {rule_key!r} needs an integer chapter_number"
            )
        if not isinstance(rule_name, str) or not rule_name.strip():
            raise InvalidGuideError(f"guide {slug!r}: rule {rule_key!r} needs a name")
        if len(rule_name) > 300:
            raise InvalidGuideError(
                f"guide {slug!r}: rule {rule_key!r} name must be at most 300 characters"
            )
        if not isinstance(instructions, str) or not instructions.strip():
            raise InvalidGuideError(f"guide {slug!r}: rule {rule_key!r} needs instructions")
        if not isinstance(order, int) or isinstance(order, bool) or order < 1:
            raise InvalidGuideError(
                f"guide {slug!r}: rule {rule_key!r} needs an order of at least 1"
            )
        rules.append(
            GuideRule(
                rule_key=rule_key,
                chapter_number=chapter_number,
                name=rule_name,
                instructions=instructions,
                order=order,
            )
        )

    definition = GuideDefinition(
        slug=slug,
        name=name,
        description=description,
        version=version,
        rules=tuple(rules),
        chapter_titles=chapter_titles,
        extra_chapter_titles=extra_chapter_titles,
        is_nigerian=is_nigerian,
        source=source,
    )
    validate_definition(definition)
    return definition


def _parse_titles(raw: Any, slug: str, *, field: str) -> tuple[tuple[int, str], ...]:
    if raw is None:
        raw = []
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = raw
    else:
        raise InvalidGuideError(f"guide {slug!r}: {field} must be a list of [number, title]")

    titles: list[tuple[int, str]] = []
    for item in items:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise InvalidGuideError(
                f"guide {slug!r}: each {field} entry must be [chapter_number, title]"
            )
        number, title = item
        try:
            number = int(number)
        except (TypeError, ValueError) as error:
            raise InvalidGuideError(
                f"guide {slug!r}: {field} chapter numbers must be integers"
            ) from error
        if not isinstance(title, str) or not title.strip():
            raise InvalidGuideError(
                f"guide {slug!r}: {field} chapter {number} needs a title"
            )
        titles.append((number, title))
    return tuple(titles)


class ImportGuideUseCase:
    """Imports one guide version as JSON (Build Plan Slice 4: "Admin JSON import + preview
    endpoint"). Validates first, so a broken file never reaches the table, and never revises
    a version that already exists - an import is additive only.
    """

    def __init__(self, repository: GuideRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._uow = unit_of_work

    def execute(self, *, user_id: int, payload: dict[str, Any]) -> GuideDefinition:
        definition = build_definition_from_payload(payload, source="import")
        try:
            imported = self._repository.add(definition, created_by_user_id=user_id)
            self._uow.commit()
        except Exception:
            self._uow.rollback()
            raise
        return imported


class SeedGuidesUseCase:
    """Loads the five Nigerian guides and the FELC example into an empty database, once per
    version (Build Plan Slice 4: "segment_templates.py becomes a seed loader").

    Re-runnable and additive: a version that already exists is skipped, not overwritten, so
    restarting the app cannot change the guide a project already generated with.
    """

    def __init__(self, repository: GuideRepository, unit_of_work: UnitOfWork) -> None:
        self._repository = repository
        self._uow = unit_of_work

    def execute(self) -> int:
        created = 0
        for guide in SEEDED_GUIDES:
            if self._repository.get_version(guide.slug, guide.version) is not None:
                continue
            try:
                self._repository.add(guide, created_by_user_id=None)
                # Commit this version before the next insert, whose conflict recovery may roll
                # back the whole session.
                self._uow.commit()
            except DuplicateGuideVersionError:
                # Two workers booting at the same time can both pass the check above; the
                # loser's insert hits the unique constraint. Skip only when that exact
                # version now exists; a slug collision alone is not a successful seed.
                if self._repository.get_version(guide.slug, guide.version) is None:
                    raise
                continue
            created += 1
        self._uow.commit()
        return created
