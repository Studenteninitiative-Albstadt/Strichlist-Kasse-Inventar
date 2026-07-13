"""Identity, authentication and trusted-device models.

The custom `User` is set as `AUTH_USER_MODEL` and MUST exist before the very
first migration — swapping it afterwards is extremely painful in Django.
"""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel

from .managers import UserManager


class UserKind(models.TextChoices):
    """Discriminator for the three kinds of identity in the system."""

    BAR_STAFF = "bar_staff", "Bar-Personal"
    MEMBER = "member", "Mitglied"
    ADMIN = "admin", "Admin"


class User(AbstractBaseUser, PermissionsMixin):
    """Single user table for bar staff, members and admins.

    `kind` selects the auth flow (see docs/auth.md):
      - bar_staff -> username + password, per-person attribution at the bar
      - member    -> PIN + trusted-device + one-time TOTP enrollment
      - admin     -> password + mandatory TOTP
    Role/permission is carried by Django Groups (Bar, Member, Ausschuss, Admin).
    """

    username = models.CharField("Benutzername", max_length=150, unique=True)
    display_name = models.CharField("Anzeigename", max_length=150, blank=True)
    kind = models.CharField(
        max_length=16, choices=UserKind.choices, default=UserKind.MEMBER
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    # Brute-force protection (see apps.accounts.lockout): exponential backoff
    # from the 3rd consecutive wrong password.
    password_failed_attempts = models.PositiveIntegerField(default=0)
    password_locked_until = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "Benutzer"
        verbose_name_plural = "Benutzer"

    def __str__(self):
        return self.display_name or self.username

    def has_role(self, name: str) -> bool:
        """True if the user belongs to the given role group.

        Roles live in Django Groups (a user may hold several); `kind` is only the
        primary login flow, not the permission source.
        """
        return self.groups.filter(name=name).exists()

    @property
    def role_names(self) -> list[str]:
        return list(self.groups.values_list("name", flat=True))


class TrustedDevice(TimeStampedModel):
    """A device a member has enrolled, so PIN-only login is allowed for a while.

    The raw device token is never stored — only its hash. The token lives in an
    httpOnly cookie on the member's device. See docs/auth.md.
    """

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="trusted_devices"
    )
    token_hash = models.CharField(max_length=128, unique=True)
    label = models.CharField(max_length=120, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "Vertrautes Gerät"
        verbose_name_plural = "Vertraute Geräte"

    def __str__(self):
        return f"{self.user} · {self.label or 'Gerät'}"

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at
