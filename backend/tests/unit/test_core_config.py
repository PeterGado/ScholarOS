import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_fake_ai_provider_is_rejected_in_production():
    with pytest.raises(ValidationError):
        Settings(environment="production", ai_provider="fake")


def test_fake_ai_provider_is_allowed_outside_production():
    settings = Settings(environment="test", ai_provider="fake")
    assert settings.ai_provider == "fake"


def test_a_real_provider_is_allowed_in_production():
    settings = Settings(environment="production", ai_provider="google_genai")
    assert settings.ai_provider == "google_genai"


def test_blank_auth_values_are_treated_as_unset():
    """`AUTH_USERNAME=`/`AUTH_PASSWORD_HASH=` with nothing after the `=` is how a local `.env`
    records "no pre-provisioned account configured yet" - it must not read as a partially
    configured credential (that crash-looped a fresh `uvicorn app.main:app`).
    """
    settings = Settings(auth_username="", auth_password_hash="   ")
    assert settings.auth_username is None
    assert settings.auth_password_hash is None


def test_blank_database_url_is_not_silently_replaced_by_the_default():
    """The auth normalization is scoped to the two auth fields on purpose: a blank required
    setting must keep its blank value so the engine construction fails loudly, rather than
    being quietly swapped for the development default (here, local SQLite).
    """
    settings = Settings(database_url="")
    assert settings.database_url == ""


def test_blank_cors_origins_still_fails_validation():
    """Same reasoning as the database URL: a blank origin list is a misconfiguration, and
    Settings construction (process startup) is where it must surface.
    """
    with pytest.raises(ValidationError):
        Settings(cors_allowed_origins="")
