from dataclasses import replace

import pytest

from app.modules.guide.application.guides import (
    ImportGuideUseCase,
    ListGuidesUseCase,
    PreviewGuideUseCase,
    SeedGuidesUseCase,
    build_definition_from_payload,
)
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
from app.modules.guide.domain.seeds import SEEDED_GUIDES


class _MemoryGuideRepository:
    """In-memory repository - the seam that lets these tests prove the guide logic with no
    database, and the same seam a future store would implement instead of SQLAlchemy.
    """

    def __init__(self) -> None:
        self.guides: dict[str, list[GuideDefinition]] = {}

    def list_latest(self) -> tuple[GuideDefinition, ...]:
        return tuple(
            sorted(
                (versions[-1] for versions in self.guides.values()),
                key=lambda guide: guide.name,
            )
        )

    def list_latest_visible(self, *, user_id: int) -> tuple[GuideDefinition, ...]:
        return tuple(
            guide
            for guide in self.list_latest()
            if guide.created_by_user_id is None or guide.created_by_user_id == user_id
        )

    def get_latest(self, slug: str) -> GuideDefinition | None:
        versions = self.guides.get(slug)
        return versions[-1] if versions else None

    def get_version(self, slug: str, version: int) -> GuideDefinition | None:
        for candidate in self.guides.get(slug, []):
            if candidate.version == version:
                return candidate
        return None

    def add(
        self, definition: GuideDefinition, *, created_by_user_id: int | None = None
    ) -> GuideDefinition:
        if self.get_version(definition.slug, definition.version) is not None:
            raise DuplicateGuideVersionError(slug=definition.slug, version=definition.version)
        stored = replace(definition, created_by_user_id=created_by_user_id)
        self.guides.setdefault(definition.slug, []).append(stored)
        return stored


class _MemoryUnitOfWork:
    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass


def _definition(**overrides) -> GuideDefinition:
    base = {
        "slug": "test_guide",
        "name": "Test guide",
        "description": "A guide used by tests.",
        "version": 1,
        "rules": (
            GuideRule("ch1.a", 1, "Ch1: A", "Write A.", 1),
            GuideRule("ch2.a", 2, "Ch2: A", "Write A.", 1),
            GuideRule("ch3.a", 3, "Ch3: A", "Write A.", 1),
        ),
        "chapter_titles": ((1, "Chapter 1"), (2, "Chapter 2"), (3, "Chapter 3")),
    }
    base.update(overrides)
    return GuideDefinition(**base)


def test_every_seeded_guide_passes_validation():
    for guide in SEEDED_GUIDES:
        validate_definition(guide)


def test_the_catalogue_has_five_nigerian_guides_and_one_example():
    nigerian = [guide for guide in SEEDED_GUIDES if guide.is_nigerian]
    examples = [guide for guide in SEEDED_GUIDES if not guide.is_nigerian]

    assert len(nigerian) == 5
    assert [guide.slug for guide in examples] == ["felc-unimas-fyp1"]


def test_every_seeded_guide_covers_chapters_one_to_three():
    for guide in SEEDED_GUIDES:
        chapters = {rule.chapter_number for rule in guide.rules}
        assert chapters == {1, 2, 3}, guide.slug


def test_a_rule_may_not_target_chapter_four():
    with pytest.raises(InvalidGuideError, match="never generated"):
        validate_definition(
            _definition(
                rules=(*_definition().rules, GuideRule("ch4.a", 4, "Ch4: A", "Write A.", 1))
            )
        )


def test_a_chapter_without_rules_is_rejected():
    with pytest.raises(InvalidGuideError, match="chapter 3 has no rules"):
        validate_definition(_definition(rules=_definition().rules[:2]))


def test_a_chapter_without_a_title_is_rejected():
    with pytest.raises(InvalidGuideError, match="chapter 3 has no title"):
        validate_definition(
            _definition(chapter_titles=((1, "Chapter 1"), (2, "Chapter 2")))
        )


def test_duplicate_rule_keys_are_rejected():
    duplicate = GuideRule("ch1.a", 1, "Ch1: A again", "Write A again.", 2)
    with pytest.raises(InvalidGuideError, match=r"duplicate rule_key 'ch1\.a'"):
        validate_definition(_definition(rules=(*_definition().rules, duplicate)))


def test_two_rules_at_the_same_order_in_one_chapter_are_rejected():
    clash = GuideRule("ch1.b", 1, "Ch1: B", "Write B.", 1)
    with pytest.raises(InvalidGuideError, match="two rules at order 1"):
        validate_definition(_definition(rules=(*_definition().rules, clash)))


def test_duplicate_rule_names_are_rejected():
    duplicate = GuideRule("ch2.duplicate", 2, "Ch1: A", "Write another section.", 2)

    with pytest.raises(InvalidGuideError, match=r"duplicate rule name 'Ch1: A'"):
        validate_definition(_definition(rules=(*_definition().rules, duplicate)))


def test_import_payload_names_the_field_that_is_wrong():
    payload = {
        "slug": "imported",
        "name": "Imported",
        "description": "Imported guide.",
        "chapter_titles": [[1, "Chapter 1"], [2, "Chapter 2"], [3, "Chapter 3"]],
        "rules": [
            {"rule_key": "ch1.a", "chapter_number": 1, "name": "Ch1: A", "order": 1},
            {"rule_key": "ch2.a", "chapter_number": 2, "name": "Ch2: A", "instructions": "B.", "order": 1},
            {"rule_key": "ch3.a", "chapter_number": 3, "name": "Ch3: A", "instructions": "C.", "order": 1},
        ],
    }

    with pytest.raises(InvalidGuideError, match=r"rule 'ch1\.a' needs instructions"):
        build_definition_from_payload(payload, source="import")


def test_a_valid_import_payload_becomes_an_import_sourced_guide():
    payload = {
        "slug": "imported",
        "name": "Imported",
        "description": "Imported guide.",
        "chapter_titles": {"1": "Chapter 1", "2": "Chapter 2", "3": "Chapter 3"},
        "rules": [
            {"rule_key": "ch1.a", "chapter_number": 1, "name": "Ch1: A", "instructions": "A.", "order": 1},
            {"rule_key": "ch2.a", "chapter_number": 2, "name": "Ch2: A", "instructions": "B.", "order": 1},
            {"rule_key": "ch3.a", "chapter_number": 3, "name": "Ch3: A", "instructions": "C.", "order": 1},
        ],
    }

    definition = build_definition_from_payload(payload, source="import")

    assert definition.source == "import"
    assert definition.chapter_title(2) == "Chapter 2"
    assert [rule.rule_key for rule in definition.rules] == ["ch1.a", "ch2.a", "ch3.a"]


def test_preview_lists_chapters_in_order_and_carries_the_confirmation_note():
    repository = _MemoryGuideRepository()
    SeedGuidesUseCase(repository, _MemoryUnitOfWork()).execute()

    preview = PreviewGuideUseCase(repository).execute(
        user_id=1, slug="apa7_business_social_sciences"
    )

    assert [chapter.chapter_number for chapter in preview.chapters] == [1, 2, 3]
    assert preview.chapters[0].title == "Chapter 1: Introduction"
    assert preview.chapters[0].rules[0].name == "Ch1: Background of the Study"
    assert "not an official rule" in preview.department_confirmation_note


def test_one_account_cannot_preview_another_accounts_import():
    repository = _MemoryGuideRepository()
    payload = {
        "slug": "someone_elses",
        "name": "Someone else's",
        "description": "Imported by another account.",
        "chapter_titles": [[1, "Chapter 1"], [2, "Chapter 2"], [3, "Chapter 3"]],
        "rules": [
            {"rule_key": "ch1.a", "chapter_number": 1, "name": "Ch1: A", "instructions": "A."},
            {"rule_key": "ch2.a", "chapter_number": 2, "name": "Ch2: A", "instructions": "B."},
            {"rule_key": "ch3.a", "chapter_number": 3, "name": "Ch3: A", "instructions": "C."},
        ],
    }
    ImportGuideUseCase(repository, _MemoryUnitOfWork()).execute(
        user_id=1, payload=payload
    )

    with pytest.raises(GuideNotFoundError):
        PreviewGuideUseCase(repository).execute(user_id=2, slug="someone_elses")

    assert PreviewGuideUseCase(repository).execute(user_id=1, slug="someone_elses").slug == "someone_elses"


def test_one_account_does_not_list_another_accounts_import():
    repository = _MemoryGuideRepository()
    SeedGuidesUseCase(repository, _MemoryUnitOfWork()).execute()
    ImportGuideUseCase(repository, _MemoryUnitOfWork()).execute(
        user_id=1,
        payload={
            "slug": "mine",
            "name": "Mine",
            "description": "My import.",
            "chapter_titles": [[1, "Chapter 1"], [2, "Chapter 2"], [3, "Chapter 3"]],
            "rules": [
                {"rule_key": "ch1.a", "chapter_number": 1, "name": "Ch1: A", "instructions": "A."},
                {"rule_key": "ch2.a", "chapter_number": 2, "name": "Ch2: A", "instructions": "B."},
                {"rule_key": "ch3.a", "chapter_number": 3, "name": "Ch3: A", "instructions": "C."},
            ],
        },
    )

    slugs = {guide.slug for guide in ListGuidesUseCase(repository).execute(user_id=1)}
    other_slugs = {guide.slug for guide in ListGuidesUseCase(repository).execute(user_id=2)}

    assert "mine" in slugs
    assert "mine" not in other_slugs
    assert "apa7_business_social_sciences" in other_slugs


def test_importing_the_same_version_twice_is_rejected():
    repository = _MemoryGuideRepository()
    use_case = ImportGuideUseCase(repository, _MemoryUnitOfWork())
    payload = {
        "slug": "imported",
        "name": "Imported",
        "description": "Imported guide.",
        "chapter_titles": [[1, "Chapter 1"], [2, "Chapter 2"], [3, "Chapter 3"]],
        "rules": [
            {"rule_key": "ch1.a", "chapter_number": 1, "name": "Ch1: A", "instructions": "A."},
            {"rule_key": "ch2.a", "chapter_number": 2, "name": "Ch2: A", "instructions": "B."},
            {"rule_key": "ch3.a", "chapter_number": 3, "name": "Ch3: A", "instructions": "C."},
        ],
    }

    use_case.execute(user_id=1, payload=payload)

    with pytest.raises(DuplicateGuideVersionError):
        use_case.execute(user_id=1, payload=payload)


def test_seeding_twice_creates_nothing_the_second_time():
    repository = _MemoryGuideRepository()
    use_case = SeedGuidesUseCase(repository, _MemoryUnitOfWork())

    first = use_case.execute()
    second = use_case.execute()

    assert first == len(SEEDED_GUIDES)
    assert second == 0
    assert len(repository.list_latest()) == len(SEEDED_GUIDES)
