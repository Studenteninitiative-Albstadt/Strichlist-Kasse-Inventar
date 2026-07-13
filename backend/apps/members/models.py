"""Member profiles and the Strichliste (tally) domain.

Members are created only by an admin (no self-registration). The canonical money
movement on settlement and stock movement on consumption are recorded in the
`payments` / `inventory` / `audit` ledgers; the models here reference them.
"""

from django.conf import settings
from django.db import models

from apps.core.models import PriceTier, TimeStampedModel, UUIDModel


class MemberProfile(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="member_profile",
    )
    pin = models.CharField(max_length=128, blank=True)  # hashed, never plaintext
    totp_enrolled = models.BooleanField(default=False)

    # PIN brute-force protection (see apps.accounts.lockout): 2nd consecutive
    # failure -> 30 s wait, 3rd -> hard lock until an admin unlocks.
    pin_failed_attempts = models.PositiveIntegerField(default=0)
    pin_wait_until = models.DateTimeField(null=True, blank=True)
    pin_locked = models.BooleanField(default=False)
    # NB: the "Ausschuss" role is a Django Group, not a field here — a member may
    # hold several roles. See apps.accounts.signals + docs/auth.md.

    class Meta:
        verbose_name = "Mitglied"
        verbose_name_plural = "Mitglieder"

    def __str__(self):
        return str(self.user)


class TallyEntry(UUIDModel, TimeStampedModel):
    """A single stroke ("Strich") booked by a member."""

    member = models.ForeignKey(
        MemberProfile, on_delete=models.PROTECT, related_name="entries"
    )
    price_tier = models.CharField(max_length=16, choices=PriceTier.choices)
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tally_entries",
    )
    quantity = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tally_entries",
    )
    # Settlement bookkeeping: an entry is "open" while settled_at IS NULL. When a
    # PaymentRequest is confirmed (four-eyes), all of that member's open entries
    # are stamped settled_at=now and linked to the settling request.
    settled_at = models.DateTimeField(null=True, blank=True)
    settlement = models.ForeignKey(
        "members.PaymentRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="settled_entries",
    )
    # Append-only undo: a stroke is never deleted. Undoing creates a compensating
    # entry with the negated amount that points back at the original. OneToOne so
    # an entry can be reversed at most once (DB-enforced).
    reverses = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_by",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Strich"
        verbose_name_plural = "Striche"

    def __str__(self):
        kind = "Storno" if self.reverses_id else "Strich"
        return f"{kind} {self.amount} € · {self.member}"

    @property
    def is_reversal(self) -> bool:
        return self.reverses_id is not None


class PaymentRequestState(models.TextChoices):
    PENDING = "pending", "Offen"
    CONFIRMED = "confirmed", "Bestätigt"
    CANCELLED = "cancelled", "Storniert"


class PaymentRequest(UUIDModel, TimeStampedModel):
    """A member's request to settle their tally — needs four-eyes confirmation.

    Server-enforced rule: `confirmed_by` must differ from `requested_by` and hold
    the `can_confirm_payment` permission (ideally the `Ausschuss` group).
    """

    member = models.ForeignKey(
        MemberProfile, on_delete=models.PROTECT, related_name="payment_requests"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    state = models.CharField(
        max_length=16,
        choices=PaymentRequestState.choices,
        default=PaymentRequestState.PENDING,
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_payment_requests",
    )
    # Optional: the request is directed at ONE named confirmer, who approves it
    # on their own device with their own PIN (no PIN sharing across devices).
    confirmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="directed_payment_requests",
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_payment_requests",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Zahlungsanfrage {self.amount} € · {self.member} ({self.get_state_display()})"

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Zahlungsanfrage"
        verbose_name_plural = "Zahlungsanfragen"
        permissions = [("can_confirm_payment", "Kann Zahlungen im 4-Augen-Prinzip bestätigen")]
        constraints = [
            # A member can have at most one open request at a time — prevents
            # double-click duplicates and phantom settlements (DB-enforced).
            models.UniqueConstraint(
                fields=["member"],
                condition=models.Q(state="pending"),
                name="uniq_pending_paymentrequest_per_member",
            ),
        ]
