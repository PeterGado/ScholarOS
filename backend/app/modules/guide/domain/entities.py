from dataclasses import dataclass

from app.modules.guide.domain.exceptions import InvalidGuideError

__all__ = ["GuideDefinition", "GuideRule", "validate_definition"]

SUPPORTED_CHAPTERS = (1, 2, 3)
"""The chapters a credit buys (Pricing §2.1: one credit = one complete Chapter 1-3 project).
Chapters 4-5 are quoted manual work, never generated, so a guide's chapter titles may describe
them for the student but no rule may require them."""


@dataclass(frozen=True)
class GuideRule:
    """One ordered writing rule inside a guide - the (name, instructions) pair a Writing
    Segment is created from when a project applies the guide.

    `rule_key` is stable across guide versions (e.g. `ch1.background`) so a later version can
    be diffed rule by rule, and so a generated chapter section can remember which rule
    produced it even after the guide is revised. `name` is what the student sees, and is
    allowed to change between versions - that is exactly what a version is for.
    """

    rule_key: str
    chapter_number: int
    name: str
    instructions: str
    order: int


@dataclass(frozen=True)
class GuideDefinition:
    """A department's writing format expressed as data (Build Plan Slice 4): the chapter
    titles, the ordered rules inside them, and each rule's own instructions. Switching a
    project's guide therefore changes what the output looks like with no code change and no
    deploy.

    Immutable on purpose: a change is a new row in `guide_version`, never an edit of a version
    a project already generated with, so what a student was given stays reproducible.

    `chapter_titles` is ordered and limited to chapters 1-3 because that is all a credit buys;
    `extra_chapter_titles` documents what the same format calls chapters 4-5 for display only
    (engineering report's "Results and Discussion", for example) so the guide can explain the
    whole format without implying ScholarOS generates it.
    """

    slug: str
    name: str
    description: str
    version: int
    rules: tuple[GuideRule, ...]
    chapter_titles: tuple[tuple[int, str], ...]
    is_nigerian: bool = True
    source: str = "seed"
    extra_chapter_titles: tuple[tuple[int, str], ...] = ()
    created_by_user_id: int | None = None
    guide_version_id: int | None = None
    """The stored version row, when this definition was read back rather than built in
    code. What a project chapter pins to, so a later guide revision never changes a
    chapter a student already started."""

    def rules_for_chapter(self, chapter_number: int) -> tuple[GuideRule, ...]:
        return tuple(
            sorted(
                (rule for rule in self.rules if rule.chapter_number == chapter_number),
                key=lambda rule: rule.order,
            )
        )

    def chapter_title(self, chapter_number: int) -> str:
        for number, title in self.chapter_titles:
            if number == chapter_number:
                return title
        raise InvalidGuideError(
            f"guide {self.slug!r} has no title for chapter {chapter_number}"
        )


def validate_definition(definition: GuideDefinition) -> None:
    """Rejects a guide at import time, with a readable reason, instead of letting a broken
    one reach a student's generation (Slice 4 acceptance: "an invalid guide is rejected at
    import with a readable error").

    Checks only what would actually break generation or silently produce the wrong format:
    the identity is present, every chapter 1-3 has a title and at least one rule, rule keys
    and orders are unique within a chapter, and no rule claims a chapter outside 1-3. It does
    not grade the instructions' writing quality - that is a human judgement, not a schema one.
    """
    if not definition.slug.strip():
        raise InvalidGuideError("slug must not be blank")
    if not definition.name.strip():
        raise InvalidGuideError("name must not be blank")
    if definition.version < 1:
        raise InvalidGuideError("version must be at least 1")

    titled = {number for number, _ in definition.chapter_titles}
    if len(titled) != len(definition.chapter_titles):
        raise InvalidGuideError("chapter_titles must list each chapter number once")
    for number in SUPPORTED_CHAPTERS:
        if number not in titled:
            raise InvalidGuideError(f"chapter {number} has no title")
    for number, title in definition.chapter_titles:
        if number not in SUPPORTED_CHAPTERS:
            raise InvalidGuideError(f"chapter {number} is not a supported chapter")
        if not title.strip():
            raise InvalidGuideError(f"chapter {number} has a blank title")

    if not definition.rules:
        raise InvalidGuideError("a guide must define at least one rule")

    seen_keys: set[str] = set()
    seen_names: set[str] = set()
    orders_by_chapter: dict[int, set[int]] = {}
    chapters_with_rules: set[int] = set()
    for rule in definition.rules:
        if not rule.rule_key.strip():
            raise InvalidGuideError("every rule needs a rule_key")
        if rule.rule_key in seen_keys:
            raise InvalidGuideError(f"duplicate rule_key {rule.rule_key!r}")
        seen_keys.add(rule.rule_key)

        if rule.chapter_number not in SUPPORTED_CHAPTERS:
            raise InvalidGuideError(
                f"rule {rule.rule_key!r} targets chapter {rule.chapter_number}, "
                "which is never generated or credited"
            )
        if not rule.name.strip():
            raise InvalidGuideError(f"rule {rule.rule_key!r} has a blank name")
        if rule.name in seen_names:
            raise InvalidGuideError(f"duplicate rule name {rule.name!r}")
        seen_names.add(rule.name)
        if not rule.instructions.strip():
            raise InvalidGuideError(f"rule {rule.rule_key!r} has blank instructions")

        orders = orders_by_chapter.setdefault(rule.chapter_number, set())
        if rule.order in orders:
            raise InvalidGuideError(
                f"chapter {rule.chapter_number} has two rules at order {rule.order}"
            )
        orders.add(rule.order)
        chapters_with_rules.add(rule.chapter_number)

    for number in SUPPORTED_CHAPTERS:
        if number not in chapters_with_rules:
            raise InvalidGuideError(f"chapter {number} has no rules")
