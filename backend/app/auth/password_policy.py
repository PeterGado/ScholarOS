from app.auth.exceptions import (
    PasswordMissingLetterOrNumberError,
    WeakPasswordError,
)

__all__ = ["MINIMUM_PASSWORD_LENGTH", "validate_password_policy"]

MINIMUM_PASSWORD_LENGTH = 8
"""The owner's rule (2026-12-04): at least 8 characters, and the password must contain a letter
and a number. This replaces the 12-character minimum that had been in place since 2026-10-06
(NIST 800-63B's "length over complexity" preference, applied when registration opened to the
public). The reversal is deliberate - a number requirement was asked for - and the real strength
control stays where it was: the HIBP breached-password check (app.auth.password_strength) on
every registration, password reset and password set.

One function, three call sites (registration, password reset, connecting a Google account to a
password): the rule existed in three separate length checks before this, which is exactly how a
policy drifts.
"""


def validate_password_policy(password: str) -> None:
    """Rejects a password that is too short, or that lacks a letter or lacks a number.

    Length is checked first so the most common failure ("short") keeps the message it always
    had; the format rule is a second, separate rejection so the caller can tell the two apart
    and the user is told exactly what is wrong. Neither message echoes the password.
    """
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise WeakPasswordError(minimum_length=MINIMUM_PASSWORD_LENGTH)
    if not any(character.isalpha() for character in password) or not any(
        character.isdigit() for character in password
    ):
        raise PasswordMissingLetterOrNumberError()
