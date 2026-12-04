from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.auth.entities import AuthSession
from app.auth.exceptions import (
    BotVerificationFailedError,
    EmailAlreadyInUseError,
    InvalidInviteCodeError,
    PasswordCompromisedError,
    PasswordMissingLetterOrNumberError,
    WeakPasswordError,
)
from app.auth.hashing import hash_password, verify_password
from app.auth.registration import MINIMUM_PASSWORD_LENGTH, RegisterUserUseCase
from app.auth.repository import (
    AuthSessionRepository,
    UserAccountRepository,
    UserCredentialLookup,
    UserRegistrationRepository,
)
from app.auth.service import AuthService


@dataclass
class FakeUserCredential:
    user_id: int
    username: str
    password_hash: str
    email: str | None = None
    email_verified: bool = True
    google_subject: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class FakeUserCredentialLookup(UserCredentialLookup):
    def __init__(self, *users: FakeUserCredential):
        self._by_username = {u.username: u for u in users}
        self._by_email = {u.email: u for u in users if u.email}

    def get_by_username(self, username: str) -> FakeUserCredential | None:
        return self._by_username.get(username)

    def get_by_email(self, email: str) -> FakeUserCredential | None:
        return self._by_email.get(email)


class FakeUserRegistrationRepository(UserRegistrationRepository):
    def __init__(self, lookup: FakeUserCredentialLookup, *, raise_integrity_error: bool = False) -> None:
        self._lookup = lookup
        self._next_id = max([u.user_id for u in lookup._by_username.values()], default=0) + 1
        self._raise_integrity_error = raise_integrity_error
        self.created: list[FakeUserCredential] = []

    def create(
        self, *, username: str, password_hash: str, email: str | None = None, email_verified: bool = True
    ) -> FakeUserCredential:
        if self._raise_integrity_error:
            raise IntegrityError("INSERT INTO users", (), Exception("UNIQUE constraint failed: users.email"))
        user = FakeUserCredential(
            user_id=self._next_id, username=username, password_hash=password_hash, email=email,
            email_verified=email_verified,
        )
        self._next_id += 1
        self._lookup._by_username[username] = user
        if email:
            self._lookup._by_email[email] = user
        self.created.append(user)
        return user


class FakeUserAccountRepository(UserAccountRepository):
    def __init__(self, lookup: FakeUserCredentialLookup) -> None:
        self._lookup = lookup

    def update_password_hash(self, user_id: int, password_hash: str) -> None:
        raise NotImplementedError("not exercised by these tests")

    def update_email(self, user_id: int, email: str | None) -> None:
        user = next(u for u in self._lookup._by_username.values() if u.user_id == user_id)
        if user.email is not None:
            self._lookup._by_email.pop(user.email, None)
        user.email = email
        if email is not None:
            self._lookup._by_email[email] = user

    def mark_email_verified(self, user_id: int) -> None:
        raise NotImplementedError("not exercised by these tests")

    def set_google_subject(self, user_id: int, google_subject: str) -> None:
        raise NotImplementedError("not exercised by these tests")


class FakeAuthSessionRepository(AuthSessionRepository):
    def __init__(self):
        self._by_hash: dict[str, AuthSession] = {}
        self._next_id = 1

    def create(self, *, user_id: int, token_hash: str) -> AuthSession:
        session = AuthSession(session_id=self._next_id, user_id=user_id, token_hash=token_hash, started_at=datetime.now(UTC))
        self._next_id += 1
        self._by_hash[token_hash] = session
        return session

    def get_by_token_hash(self, token_hash: str) -> AuthSession | None:
        return self._by_hash.get(token_hash)

    def end(self, session: AuthSession) -> None:
        session.ended_at = datetime.now(UTC)

    def touch(self, session: AuthSession) -> None:
        session.last_active_at = datetime.now(UTC)

    def end_all_for_user(self, user_id: int) -> None:
        now = datetime.now(UTC)
        for session in self._by_hash.values():
            if session.user_id == user_id and session.ended_at is None:
                session.ended_at = now


class FakeUnitOfWork:
    def __init__(self):
        self.committed = False
        self.rolled_back = False

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def _build_use_case(
    *,
    existing_users=(),
    required_invite_code=None,
    raise_integrity_error=False,
    is_breached=lambda password: False,
    unverified_email_reap_after_hours=48,
    wire_user_accounts=True,
    turnstile_secret_key=None,
    verify_turnstile=lambda token, *, secret_key: True,
):
    lookup = FakeUserCredentialLookup(*existing_users)
    registration = FakeUserRegistrationRepository(lookup, raise_integrity_error=raise_integrity_error)
    auth_service = AuthService(FakeAuthSessionRepository(), lookup, FakeUnitOfWork())
    user_accounts = FakeUserAccountRepository(lookup) if wire_user_accounts else None
    use_case = RegisterUserUseCase(
        lookup,
        registration,
        auth_service,
        FakeUnitOfWork(),
        required_invite_code=required_invite_code,
        is_breached=is_breached,
        user_accounts=user_accounts,
        unverified_email_reap_after_hours=unverified_email_reap_after_hours,
        turnstile_secret_key=turnstile_secret_key,
        verify_turnstile=verify_turnstile,
    )
    return use_case, lookup, registration


def test_registering_a_new_user_returns_a_usable_session_token():
    use_case, lookup, _ = _build_use_case()

    token = use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    assert isinstance(token, str) and token
    created = lookup.get_by_email("new-researcher@example.com")
    assert created is not None
    assert verify_password("a-real-password1", created.password_hash)


def test_registration_derives_a_username_from_the_email_local_part():
    use_case, lookup, _ = _build_use_case()

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    created = lookup.get_by_email("new-researcher@example.com")
    assert created.username == "new-researcher"


def test_registration_derives_a_non_colliding_username_when_the_local_part_is_taken():
    existing = FakeUserCredential(user_id=1, username="new-researcher", password_hash=hash_password("whatever123"))
    use_case, lookup, _ = _build_use_case(existing_users=[existing])

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    created = lookup.get_by_email("new-researcher@example.com")
    assert created.username == "new-researcher2"


def test_a_new_password_account_starts_out_unverified():
    use_case, lookup, _ = _build_use_case()

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    created = lookup.get_by_email("new-researcher@example.com")
    assert created.email_verified is False


def test_registering_an_already_registered_email_is_rejected():
    existing = FakeUserCredential(
        user_id=1, username="taken", password_hash=hash_password("whatever123"), email="taken@example.com"
    )
    use_case, _, _ = _build_use_case(existing_users=[existing])

    with pytest.raises(EmailAlreadyInUseError):
        use_case.execute(email="taken@example.com", password="a-real-password1", invite_code=None)


def test_a_recently_squatted_unverified_email_is_still_rejected():
    """The whole point of the reap TTL: a brand-new unverified registration (someone who just
    hasn't checked their inbox yet) must not be bumped by a second registration attempt."""
    squatter = FakeUserCredential(
        user_id=1,
        username="squatter",
        password_hash=hash_password("whatever123"),
        email="victim@example.com",
        email_verified=False,
        created_at=datetime.now(UTC),
    )
    use_case, _, _ = _build_use_case(existing_users=[squatter])

    with pytest.raises(EmailAlreadyInUseError):
        use_case.execute(email="victim@example.com", password="a-real-password1", invite_code=None)


def test_a_verified_email_is_never_reclaimed_no_matter_how_old():
    old_but_verified = FakeUserCredential(
        user_id=1,
        username="real-owner",
        password_hash=hash_password("whatever123"),
        email="owner@example.com",
        email_verified=True,
        created_at=datetime.now(UTC) - timedelta(days=365),
    )
    use_case, _, _ = _build_use_case(existing_users=[old_but_verified])

    with pytest.raises(EmailAlreadyInUseError):
        use_case.execute(email="owner@example.com", password="a-real-password1", invite_code=None)


def test_an_abandoned_unverified_email_claim_past_the_ttl_is_reclaimed():
    """The email-squatting fix (2026-10-10): an unverified registration that never verified
    within the reap window no longer permanently blocks the real owner from registering."""
    squatter = FakeUserCredential(
        user_id=1,
        username="squatter",
        password_hash=hash_password("whatever123"),
        email="victim@example.com",
        email_verified=False,
        created_at=datetime.now(UTC) - timedelta(hours=49),
    )
    use_case, lookup, registration = _build_use_case(
        existing_users=[squatter], unverified_email_reap_after_hours=48
    )

    token = use_case.execute(email="victim@example.com", password="a-real-password1", invite_code=None)

    assert isinstance(token, str) and token
    # The real registration now owns the email.
    new_owner = lookup.get_by_email("victim@example.com")
    assert new_owner is not None
    assert new_owner.user_id != squatter.user_id
    # The squatter's old account still exists (not deleted) but no longer holds the email.
    assert squatter.email is None
    assert squatter.user_id in [u.user_id for u in lookup._by_username.values()]


def test_reclaim_is_skipped_entirely_when_no_user_accounts_repository_is_wired():
    """Matches email_verification's own opt-in-by-omission shape: a test that doesn't care
    about this feature should see the pre-fix behavior unchanged, not a crash."""
    squatter = FakeUserCredential(
        user_id=1,
        username="squatter",
        password_hash=hash_password("whatever123"),
        email="victim@example.com",
        email_verified=False,
        created_at=datetime.now(UTC) - timedelta(hours=100),
    )
    use_case, _, _ = _build_use_case(existing_users=[squatter], wire_user_accounts=False)

    with pytest.raises(EmailAlreadyInUseError):
        use_case.execute(email="victim@example.com", password="a-real-password1", invite_code=None)


def test_a_password_shorter_than_the_minimum_is_rejected():
    use_case, lookup, _ = _build_use_case()

    with pytest.raises(WeakPasswordError):
        use_case.execute(email="new-researcher@example.com", password="short", invite_code=None)

    assert lookup.get_by_email("new-researcher@example.com") is None  # nothing was created


def test_a_password_without_a_number_is_rejected():
    use_case, _, _ = _build_use_case()

    with pytest.raises(PasswordMissingLetterOrNumberError):
        use_case.execute(
            email="new-researcher@example.com",
            password="onlyletters",
            invite_code=None,
        )


def test_a_password_without_a_letter_is_rejected():
    use_case, _, _ = _build_use_case()

    with pytest.raises(PasswordMissingLetterOrNumberError):
        use_case.execute(
            email="new-researcher@example.com",
            password="1234567890",
            invite_code=None,
        )


def test_a_password_at_exactly_the_minimum_length_succeeds():
    use_case, _, _ = _build_use_case()

    token = use_case.execute(
        email="new-researcher@example.com", password="a" * (MINIMUM_PASSWORD_LENGTH - 1) + "1", invite_code=None
    )

    assert isinstance(token, str) and token


def test_a_breached_password_is_rejected():
    use_case, lookup, _ = _build_use_case(is_breached=lambda password: True)

    with pytest.raises(PasswordCompromisedError):
        use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    assert lookup.get_by_email("new-researcher@example.com") is None  # nothing was created


def test_turnstile_unconfigured_skips_verification_entirely():
    # No turnstile_secret_key wired - verify_turnstile must never even be called, exactly
    # like registration_invite_code being unset skips the invite-code check above.
    calls = []
    use_case, lookup, _ = _build_use_case(
        turnstile_secret_key=None, verify_turnstile=lambda token, *, secret_key: calls.append(token) or True
    )

    token = use_case.execute(
        email="new-researcher@example.com", password="a-real-password1", invite_code=None, turnstile_token=None
    )

    assert isinstance(token, str) and token
    assert calls == []


def test_turnstile_configured_and_token_valid_succeeds():
    use_case, lookup, _ = _build_use_case(
        turnstile_secret_key="a-real-secret", verify_turnstile=lambda token, *, secret_key: token == "good-token"
    )

    token = use_case.execute(
        email="new-researcher@example.com",
        password="a-real-password1",
        invite_code=None,
        turnstile_token="good-token",
    )

    assert isinstance(token, str) and token


def test_turnstile_configured_and_token_invalid_is_rejected():
    use_case, lookup, _ = _build_use_case(
        turnstile_secret_key="a-real-secret", verify_turnstile=lambda token, *, secret_key: False
    )

    with pytest.raises(BotVerificationFailedError):
        use_case.execute(
            email="new-researcher@example.com",
            password="a-real-password1",
            invite_code=None,
            turnstile_token="bad-token",
        )

    assert lookup.get_by_email("new-researcher@example.com") is None  # nothing was created


def test_turnstile_configured_and_token_missing_is_rejected():
    use_case, lookup, _ = _build_use_case(
        turnstile_secret_key="a-real-secret", verify_turnstile=lambda token, *, secret_key: bool(token)
    )

    with pytest.raises(BotVerificationFailedError):
        use_case.execute(
            email="new-researcher@example.com", password="a-real-password1", invite_code=None, turnstile_token=None
        )

    assert lookup.get_by_email("new-researcher@example.com") is None


def test_registration_with_no_invite_code_configured_ignores_a_supplied_code():
    use_case, lookup, _ = _build_use_case(required_invite_code=None)

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code="anything-at-all")

    assert lookup.get_by_email("new-researcher@example.com") is not None


def test_registration_with_no_invite_code_configured_works_with_none_supplied():
    use_case, lookup, _ = _build_use_case(required_invite_code=None)

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    assert lookup.get_by_email("new-researcher@example.com") is not None


def test_registration_with_a_configured_invite_code_requires_a_matching_one():
    use_case, lookup, _ = _build_use_case(required_invite_code="friends-2026")

    with pytest.raises(InvalidInviteCodeError):
        use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code="wrong-code")
    with pytest.raises(InvalidInviteCodeError):
        use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)

    assert lookup.get_by_email("new-researcher@example.com") is None  # neither attempt created anything


def test_registration_with_the_correct_invite_code_succeeds():
    use_case, lookup, _ = _build_use_case(required_invite_code="friends-2026")

    use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code="friends-2026")

    assert lookup.get_by_email("new-researcher@example.com") is not None


def test_a_race_on_email_uniqueness_is_translated_to_the_same_domain_error():
    """The get_by_email check and the create() insert are two separate statements - a second
    registration for the same email arriving in that narrow window hits the real UNIQUE
    constraint instead. Must surface as the same EmailAlreadyInUseError, not a raw IntegrityError.
    """
    use_case, _, _ = _build_use_case(raise_integrity_error=True)

    with pytest.raises(EmailAlreadyInUseError):
        use_case.execute(email="new-researcher@example.com", password="a-real-password1", invite_code=None)
