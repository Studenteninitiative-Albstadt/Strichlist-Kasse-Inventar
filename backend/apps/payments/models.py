"""Payment abstraction.

No card payment now, but the `provider` field + a code-level strategy interface
(see providers/) mean adding SumUp later is additive — a new enum value and a new
provider class, with NO schema upheaval.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel


class PaymentProvider(models.TextChoices):
    CASH = "cash", "Bar"
    MEMBER_TALLY = "member_tally", "Strichliste"
    SUMUP = "sumup", "SumUp"  # future


class PaymentState(models.TextChoices):
    PENDING = "pending", "Offen"
    AUTHORIZED = "authorized", "Autorisiert"
    CAPTURED = "captured", "Gebucht"
    FAILED = "failed", "Fehlgeschlagen"
    REFUNDED = "refunded", "Erstattet"


class Payment(UUIDModel, TimeStampedModel):
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    provider = models.CharField(max_length=16, choices=PaymentProvider.choices)
    provider_ref = models.CharField(max_length=128, blank=True)
    state = models.CharField(
        max_length=16, choices=PaymentState.choices, default=PaymentState.PENDING
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="initiated_payments",
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_payments",
    )
    # What is being settled (one of these, depending on flow).
    order = models.ForeignKey(
        "bar.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    payment_request = models.ForeignKey(
        "members.PaymentRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Zahlung"
        verbose_name_plural = "Zahlungen"

    def __str__(self):
        base = f"{self.amount} {self.currency} via {self.get_provider_display()}"
        # Whose money this is: the tally member (via the request) or initiator.
        if self.payment_request_id and self.payment_request:
            return f"{base} · {self.payment_request.member}"
        if self.initiated_by:
            return f"{base} · {self.initiated_by}"
        return base
