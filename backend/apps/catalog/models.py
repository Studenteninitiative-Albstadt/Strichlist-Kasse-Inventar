"""Reference data: drink categories, products, prices and Specials.

Catalog owns no money/stock state — it is the source of truth for *what* can be
sold and at *what price*. Prices are append-only history rows so past orders keep
the price they were charged.
"""

from decimal import Decimal

from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class DrinkCategory(TimeStampedModel):
    """e.g. Longdrink, Shot, Flaschenbier, Softdrink, Special."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Getränkekategorie"
        verbose_name_plural = "Getränkekategorien"

    def __str__(self):
        return self.name


class ProductRole(models.TextChoices):
    """Distinguishes plain products from longdrink components.

    Longdrinks are NOT modelled as one product per spirit×mixer pair; instead the
    bar order line references a `spirit` product and a `mixer` product separately.
    """

    STANDARD = "standard", "Standard"
    SPIRIT = "spirit", "Spirituose"
    MIXER = "mixer", "Softdrink / Mixer"


class Product(TimeStampedModel):
    name = models.CharField(max_length=120)
    category = models.ForeignKey(
        DrinkCategory, on_delete=models.PROTECT, related_name="products"
    )
    role = models.CharField(
        max_length=16, choices=ProductRole.choices, default=ProductRole.STANDARD
    )
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    is_special = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    # --- Einheiten (Bestand wird in Flaschen geführt, Inventur in % Füllstand) ---
    # EK-/Flaschengröße in ml (z. B. 330, 500, 700, 1000).
    container_size_ml = models.PositiveIntegerField(null=True, blank=True)
    # Flaschen pro Kiste (z. B. 20). Leer = kein Kistengebinde.
    crate_size = models.PositiveIntegerField(null=True, blank=True)
    # VK-Portionsgröße in ml (z. B. 20 für einen 2cl-Shot).
    # Leer = die ganze Flasche ist die VK-Einheit (z. B. Bier).
    serving_size_ml = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Produkt"
        verbose_name_plural = "Produkte"

    def __str__(self):
        return self.name

    @property
    def bottles_per_sale(self) -> Decimal:
        """Bottles consumed by ONE sold VK-unit: 1 for whole-bottle sales (beer),
        or a fraction like 20/700 for a 2cl serving out of a 0.7 l bottle."""
        if self.serving_size_ml and self.container_size_ml:
            return Decimal(self.serving_size_ml) / Decimal(self.container_size_ml)
        return Decimal("1")

    @property
    def current_price(self):
        """The price row valid right now (latest valid_from, not yet expired)."""
        now = timezone.now()
        return (
            self.prices.filter(valid_from__lte=now)
            .filter(Q(valid_to__isnull=True) | Q(valid_to__gt=now))
            .order_by("-valid_from")
            .first()
        )


class Price(TimeStampedModel):
    """A price valid from a point in time. Never mutated — a new row supersedes."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="prices"
    )
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-valid_from"]
        verbose_name = "Preis"
        verbose_name_plural = "Preise"

    def __str__(self):
        return f"{self.product} — {self.amount} €"


def _generate_kiosk_token() -> str:
    import secrets

    return secrets.token_urlsafe(24)


class KioskToken(TimeStampedModel):
    """Access key for the read-only drinks-menu kiosk display (`/karte?key=…`).

    The app is otherwise fully behind login; the kiosk screen instead uses an
    unguessable per-device link an admin can create and revoke. The token is
    stored in plain text deliberately: it only grants read access to drink
    names/prices and admins must be able to re-read the URL to set up a screen.
    """

    token = models.CharField(
        max_length=64, unique=True, default=_generate_kiosk_token, editable=False
    )
    label = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Kiosk-Zugang (Getränkekarte)"
        verbose_name_plural = "Kiosk-Zugänge (Getränkekarte)"

    def __str__(self):
        return self.label or f"Kiosk {self.pk}"
