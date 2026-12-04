from dataclasses import replace
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from app.database.session import build_engine, build_sessionmaker, init_db
from app.database.shared_models import User
from app.database.unit_of_work import SqlAlchemyUnitOfWork
from app.modules.guide.application import guides as guide_application
from app.modules.guide.application.guides import SeedGuidesUseCase
from app.modules.guide.domain.exceptions import DuplicateGuideVersionError
from app.modules.guide.domain.seeds import SEEDED_GUIDES
from app.modules.guide.infrastructure.models import Guide as GuideModel
from app.modules.guide.infrastructure.repositories import (
    SqlAlchemyGuideRepository,
    _is_unique_constraint,
)


@pytest.fixture()
def db_session(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'guide_repository.db'}")
    init_db(engine)
    session = build_sessionmaker(engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _create_user(db_session, username: str) -> int:
    user = User(username=username)
    db_session.add(user)
    db_session.flush()
    return user.user_id


def _guide(slug: str, *, version: int = 1):
    return replace(
        SEEDED_GUIDES[0],
        slug=slug,
        name=f"Guide {slug}",
        version=version,
        source="import",
    )


def test_family_owner_can_append_but_another_owner_cannot(db_session):
    owner_id = _create_user(db_session, "guide-owner")
    another_owner_id = _create_user(db_session, "another-guide-owner")
    repository = SqlAlchemyGuideRepository(db_session)
    definition = _guide("owned_guide")

    repository.add(definition, created_by_user_id=owner_id)
    db_session.commit()
    repository.add(replace(definition, version=2), created_by_user_id=owner_id)
    db_session.commit()

    with pytest.raises(DuplicateGuideVersionError):
        repository.add(replace(definition, version=3), created_by_user_id=another_owner_id)

    assert repository.get_version("owned_guide", 2) is not None
    assert repository.get_version("owned_guide", 3) is None


def test_seed_owner_can_append_to_null_owned_family(db_session):
    repository = SqlAlchemyGuideRepository(db_session)
    definition = _guide("seeded_guide")

    repository.add(definition, created_by_user_id=None)
    db_session.commit()
    appended = repository.add(replace(definition, version=2), created_by_user_id=None)
    db_session.commit()

    assert appended.version == 2
    assert repository.get_version("seeded_guide", 2) is not None


def test_seed_does_not_skip_a_family_collision_without_the_seed_version(db_session):
    owner_id = _create_user(db_session, "seed-collision-owner")
    db_session.add(
        GuideModel(
            slug=SEEDED_GUIDES[0].slug,
            name="User-owned collision",
            description="An unrelated guide family.",
            is_nigerian=True,
            created_by_user_id=owner_id,
        )
    )
    db_session.commit()
    repository = SqlAlchemyGuideRepository(db_session)

    with pytest.raises(DuplicateGuideVersionError):
        SeedGuidesUseCase(repository, _FakeUnitOfWork()).execute()

    assert repository.get_version(SEEDED_GUIDES[0].slug, SEEDED_GUIDES[0].version) is None


def test_seed_conflict_rollback_preserves_earlier_committed_guides(db_session, monkeypatch):
    before_conflict = replace(
        SEEDED_GUIDES[0], slug="seed_before_conflict", name="Seed before conflict"
    )
    conflicting = replace(
        SEEDED_GUIDES[0], slug="seed_conflict", name="Seed conflict"
    )
    after_conflict = replace(
        SEEDED_GUIDES[0], slug="seed_after_conflict", name="Seed after conflict"
    )
    monkeypatch.setattr(
        guide_application,
        "SEEDED_GUIDES",
        (before_conflict, conflicting, after_conflict),
    )
    session_factory = build_sessionmaker(db_session.get_bind())

    class ConcurrentSeederRepository(SqlAlchemyGuideRepository):
        conflict_inserted = False

        def add(self, definition, *, created_by_user_id=None):
            if definition.slug == conflicting.slug and not self.conflict_inserted:
                self._session.rollback()
                competing_session = session_factory()
                try:
                    SqlAlchemyGuideRepository(competing_session).add(
                        definition, created_by_user_id=None
                    )
                    competing_session.commit()
                finally:
                    competing_session.close()
                self.conflict_inserted = True
            return super().add(
                definition, created_by_user_id=created_by_user_id
            )

    repository = ConcurrentSeederRepository(db_session)
    created = SeedGuidesUseCase(
        repository, SqlAlchemyUnitOfWork(db_session)
    ).execute()

    assert created == 2
    assert repository.get_version(before_conflict.slug, before_conflict.version) is not None
    assert repository.get_version(conflicting.slug, conflicting.version) is not None
    assert repository.get_version(after_conflict.slug, after_conflict.version) is not None


def test_duplicate_version_is_translated_after_rollback(db_session):
    repository = SqlAlchemyGuideRepository(db_session)
    definition = _guide("duplicate_version")
    repository.add(definition)
    db_session.commit()

    with pytest.raises(DuplicateGuideVersionError):
        repository.add(definition)

    assert repository.get_version("duplicate_version", 1) is not None


def test_unrelated_integrity_error_from_family_insert_is_propagated(db_session):
    repository = SqlAlchemyGuideRepository(db_session)

    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        repository.add(_guide("invalid_owner"), created_by_user_id=999_999)


@pytest.mark.parametrize("constraint_name", ["uq_guide_slug", "guide_slug_key"])
def test_guide_slug_constraint_names_are_recognized(constraint_name):
    error = IntegrityError(
        "INSERT INTO guide",
        (),
        SimpleNamespace(diag=SimpleNamespace(constraint_name=constraint_name)),
    )

    assert _is_unique_constraint(
        error,
        names=("uq_guide_slug", "guide_slug_key"),
        sqlite_columns="guide.slug",
    )


def test_unrelated_named_integrity_constraint_is_not_recognized():
    error = IntegrityError(
        "INSERT INTO guide",
        (),
        SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_unrelated")),
    )

    assert not _is_unique_constraint(
        error,
        names=("uq_guide_slug", "guide_slug_key"),
        sqlite_columns="guide.slug",
    )


def test_visible_latest_guides_are_loaded_in_one_query(db_session):
    owner_id = _create_user(db_session, "visible-guide-owner")
    another_owner_id = _create_user(db_session, "hidden-guide-owner")
    repository = SqlAlchemyGuideRepository(db_session)
    repository.add(_guide("global_guide"), created_by_user_id=None)
    repository.add(_guide("owned_guide"), created_by_user_id=owner_id)
    repository.add(_guide("hidden_guide"), created_by_user_id=another_owner_id)
    db_session.commit()

    statements: list[str] = []

    def record_statement(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(db_session.get_bind(), "before_cursor_execute", record_statement)
    try:
        guides = repository.list_latest_visible(user_id=owner_id)
    finally:
        event.remove(db_session.get_bind(), "before_cursor_execute", record_statement)

    assert {guide.slug for guide in guides} == {"global_guide", "owned_guide"}
    assert len(statements) == 1


class _FakeUnitOfWork:
    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass
