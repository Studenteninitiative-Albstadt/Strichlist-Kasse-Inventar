"""POS / Bar-Betrieb — the evening cash bar.

Each order is attributed to an individual bar staff member (per-person audit).
On submit, an order writes `audit.AuditEvent` rows and `inventory.StockMovement`
rows via services — it never mutates stock counters directly.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel


class OrderState(models.TextChoices):
    OPEN = "open", "Offen"
    SUBMITTED = "submitted", "Abgeschickt"
    VOIDED = "voided", "Storniert"


class Order(UUIDModel, TimeStampedModel):
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bar_orders",
    )
    state = models.CharField(
        max_length=16, choices=OrderState.choices, default=OrderState.OPEN
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    # Server-side edit window: edits allowed until now() <= edit_deadline (~30 s).
    edit_deadline = models.DateTimeField(null=True, blank=True)
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Bestellung"
        verbose_name_plural = "Bestellungen"

    def __str__(self):
        return f"Bestellung {self.pk} ({self.get_state_display()})"


class OrderLine(UUIDModel, TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="order_lines",
    )
    # Wildcard: free-text drink with a manually entered price (no catalog product).
    is_wildcard = models.BooleanField(default=False)
    label = models.CharField(max_length=120, blank=True)
    # Longdrink components (chosen spirit + mixer), instead of a product-per-pair.
    spirit = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="spirit_order_lines",
    )
    mixer = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mixer_order_lines",
    )
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)  # snapshot
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Bestellposition"
        verbose_name_plural = "Bestellpositionen"
