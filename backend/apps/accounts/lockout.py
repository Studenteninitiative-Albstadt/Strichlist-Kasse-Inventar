"""Brute-force protection for PINs and passwords (account-level lockouts).

Rules (club decision):
  * PIN: 2nd consecutive failure -> 30 s wait; 3rd -> hard lock, only an admin
    can unlock the account again.
  * Password: from the 3rd consecutive failure an exponential wait applies:
    30 s -> 1 min -> 2 min -> 4 min -> ...

Attempts during an active wait are rejected WITHOUT counting (otherwise a
single attacker burst would escalate straight to the hard lock). Successful
authentication resets all counters. Applies everywhere the secret is checked:
login, inline four-eyes confirmation, and own-device PIN confirmation.
"""

from datetime import timedelta

from django.contrib.auth.hashers import check_password as _check_hash
from django.utils import timezone

PIN_WAIT_SECONDS = 30
PIN_HARD_LOCK_AT = 3  # consecutive failures
PASSWORD_BACKOFF_AT = 3  # first wait after this many failures
PASSWORD_BASE_WAIT_SECONDS = 30


class LockoutError(Exception):
    """Authentication refused for lockout reasons (message is user-facing)."""

    def __init__(self, message: str, *, hard: bool = False):
        super().__init__(message)
        self.hard = hard


def _remaining(until) -> int:
    return max(1, int((until - timezone.now()).total_seconds()))


def check_pin(profile, raw_pin: str) -> bool:
    """Verify a member PIN with lockout rules. Raises LockoutError when locked.

    Returns True on success (counters reset), False on a wrong PIN (counters
    escalate). Caller must hold no assumptions about timing side effects.
    """
    if profile.pin_locked:
        raise LockoutError(
            "PIN gesperrt — bitte von einem Admin freischalten lassen.", hard=True
        )
    if profile.pin_wait_until and profile.pin_wait_until > timezone.now():
        raise LockoutError(
            f"Zu viele Fehlversuche — bitte {_remaining(profile.pin_wait_until)} s warten."
        )

    if profile.pin and raw_pin and _check_hash(raw_pin, profile.pin):
        if profile.pin_failed_attempts or profile.pin_wait_until:
            profile.pin_failed_attempts = 0
            profile.pin_wait_until = None
            profile.save(update_fields=["pin_failed_attempts", "pin_wait_until"])
        return True

    profile.pin_failed_attempts += 1
    update = ["pin_failed_attempts"]
    if profile.pin_failed_attempts >= PIN_HARD_LOCK_AT:
        profile.pin_locked = True
        update.append("pin_locked")
    elif profile.pin_failed_attempts == PIN_HARD_LOCK_AT - 1:
        profile.pin_wait_until = timezone.now() + timedelta(seconds=PIN_WAIT_SECONDS)
        update.append("pin_wait_until")
    profile.save(update_fields=update)
    return False


def password_locked(user) -> int | None:
    """Seconds remaining of an active password lockout, else None."""
    until = user.password_locked_until
    if until and until > timezone.now():
        return _remaining(until)
    return None


def register_password_failure(user) -> None:
    """Escalate the password counter (30s * 2^(n-3) from the 3rd failure)."""
    user.password_failed_attempts += 1
    update = ["password_failed_attempts"]
    if user.password_failed_attempts >= PASSWORD_BACKOFF_AT:
        exponent = user.password_failed_attempts - PASSWORD_BACKOFF_AT
        wait = PASSWORD_BASE_WAIT_SECONDS * (2**exponent)
        user.password_locked_until = timezone.now() + timedelta(seconds=wait)
        update.append("password_locked_until")
    user.save(update_fields=update)


def register_password_success(user) -> None:
    if user.password_failed_attempts or user.password_locked_until:
        user.password_failed_attempts = 0
        user.password_locked_until = None
        user.save(update_fields=["password_failed_attempts", "password_locked_until"])


def unlock(user) -> None:
    """Admin unlock: clear every counter/lock on the account (+ its profile)."""
    user.password_failed_attempts = 0
    user.password_locked_until = None
    user.save(update_fields=["password_failed_attempts", "password_locked_until"])
    profile = getattr(user, "member_profile", None)
    if profile is not None:
        profile.pin_failed_attempts = 0
        profile.pin_wait_until = None
        profile.pin_locked = False
        profile.save(
            update_fields=["pin_failed_attempts", "pin_wait_until", "pin_locked"]
        )


def is_locked(user) -> bool:
    """For the admin user list: any active lock on this account?"""
    if password_locked(user):
        return True
    profile = getattr(user, "member_profile", None)
    return bool(profile and profile.pin_locked)
