from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.guide.domain.entities import GuideDefinition, GuideRule
from app.modules.guide.domain.exceptions import DuplicateGuideVersionError
from app.modules.guide.domain.repositories import GuideRepository
from app.modules.guide.infrastructure.models import Guide as GuideModel
from app.modules.guide.infrastructure.models import GuideVersion as GuideVersionModel

__all__ = ["SqlAlchemyGuideRepository"]


def _to_rules(raw: list) -> tuple[GuideRule, ...]:
    return tuple(
        GuideRule(
            rule_key=item["rule_key"],
            chapter_number=item["chapter_number"],
            name=item["name"],
            instructions=item["instructions"],
            order=item["order"],
        )
        for item in raw
    )


def _to_definition(guide: GuideModel, version: GuideVersionModel) -> GuideDefinition:
    return GuideDefinition(
        slug=guide.slug,
        name=guide.name,
        description=guide.description,
        version=version.version,
        rules=_to_rules(version.rules),
        chapter_titles=tuple(tuple(item) for item in version.chapter_titles),
        extra_chapter_titles=tuple(tuple(item) for item in version.extra_chapter_titles),
        is_nigerian=guide.is_nigerian,
        source=version.source,
        created_by_user_id=guide.created_by_user_id,
        guide_version_id=version.guide_version_id,
    )


class SqlAlchemyGuideRepository(GuideRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_latest(self) -> tuple[GuideDefinition, ...]:
        guides = self._session.scalars(select(GuideModel).order_by(GuideModel.name)).all()
        definitions: list[GuideDefinition] = []
        for guide in guides:
            version = self._latest_version(guide.guide_id)
            if version is not None:
                definitions.append(_to_definition(guide, version))
        return tuple(definitions)

    def get_latest(self, slug: str) -> GuideDefinition | None:
        guide = self._session.scalar(select(GuideModel).where(GuideModel.slug == slug))
        if guide is None:
            return None
        version = self._latest_version(guide.guide_id)
        if version is None:
            return None
        return _to_definition(guide, version)

    def get_version(self, slug: str, version: int) -> GuideDefinition | None:
        guide = self._session.scalar(select(GuideModel).where(GuideModel.slug == slug))
        if guide is None:
            return None
        row = self._session.scalar(
            select(GuideVersionModel).where(
                GuideVersionModel.guide_id == guide.guide_id,
                GuideVersionModel.version == version,
            )
        )
        if row is None:
            return None
        return _to_definition(guide, row)

    def add(self, definition: GuideDefinition, *, created_by_user_id: int | None = None) -> GuideDefinition:
        """Appends one version, creating the guide family the first time.

        Ownership is enforced here rather than in the use case because it is a storage-level
        predicate (which guide rows this account may append to): a seeded guide
        (`created_by_user_id` NULL) and another account's import are both untouchable to this
        caller, and both raise the same duplicate error the schema would - a caller cannot
        discover whether a slug exists because of someone else.
        """
        guide = self._session.scalar(select(GuideModel).where(GuideModel.slug == definition.slug))
        if guide is None:
            guide = GuideModel(
                slug=definition.slug,
                name=definition.name,
                description=definition.description,
                is_nigerian=definition.is_nigerian,
                created_by_user_id=created_by_user_id,
            )
            self._session.add(guide)
            self._session.flush()

        row = GuideVersionModel(
            guide_id=guide.guide_id,
            version=definition.version,
            rules=[
                {
                    "rule_key": rule.rule_key,
                    "chapter_number": rule.chapter_number,
                    "name": rule.name,
                    "instructions": rule.instructions,
                    "order": rule.order,
                }
                for rule in definition.rules
            ],
            chapter_titles=[list(item) for item in definition.chapter_titles],
            extra_chapter_titles=[list(item) for item in definition.extra_chapter_titles],
            source=definition.source,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as error:
            self._session.rollback()
            raise DuplicateGuideVersionError(
                slug=definition.slug, version=definition.version
            ) from error
        return _to_definition(guide, row)

    def _latest_version(self, guide_id: int) -> GuideVersionModel | None:
        return self._session.scalar(
            select(GuideVersionModel)
            .where(GuideVersionModel.guide_id == guide_id)
            .order_by(GuideVersionModel.version.desc())
            .limit(1)
        )
