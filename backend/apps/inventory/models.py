"""Inventory as an append-only ledger of stock movements.

Current stock of an item = Σ of its movement deltas. Domain apps never mutate a
counter; they append signed `StockMovement` rows (sale = negative, purchase =
positive, etc.). This keeps corrections and the future invoice-PDF ingest clean.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel


class StockItem(TimeStampedModel):
    product = models.OneToOneField(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_item",
    )
    name = models.CharField(max_length=120)
    sku = models.CharField(max_length=64, blank=True)
    unit = models.CharField(max_length=32, default="Stück")
    # Last known purchase (EK) price per unit — updated on invoice confirmation,
    # used to flag EK changes ("Abgleich"). Authoritative history is in movements.
    last_ek_price = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Lagerartikel"
        verbose_name_plural = "Lagerartikel"

    def __str__(self):
        return self.name


class MovementReason(models.TextChoices):
    SALE = "sale", "Verkauf"
    PURCHASE = "purchase", "Einkauf"
    CORRECTION = "correction", "Korrektur"
    SPOILAGE = "spoilage", "Schwund / Bruch"
    STOCKTAKE = "stocktake", "Inventur"


class StockMovement(UUIDModel, TimeStampedModel):
    """A single signed change to an item's stock. Append-only by convention."""

    item = models.ForeignKey(
        StockItem, on_delete=models.PROTECT, related_name="movements"
    )
    delta_qty = models.DecimalField(max_digits=12, decimal_places=3)  # signed
    reason = models.CharField(max_length=16, choices=MovementReason.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    unit_ek_price = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True
    )
    occurred_at = models.DateTimeField()
    note = models.TextField(blank=True)
    # Lightweight source reference (e.g. "bar.Order" + pk) — kept as text to avoid
    # a hard dependency / contenttypes coupling in the skeleton.
    source_type = models.CharField(max_length=64, blank=True)
    source_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        verbose_name = "Bestandsbewegung"
        verbose_name_plural = "Bestandsbewegungen"


class InvoiceStatus(models.TextChoices):
    UPLOADED = "uploaded", "Hochgeladen"
    PARSED = "parsed", "Geparst"
    CONFIRMED = "confirmed", "Bestätigt"


class SupplierInvoice(TimeStampedModel):
    """An uploaded supplier invoice (PDF) and its parse/confirm lifecycle."""

    supplier_name = models.CharField(max_length=160, blank=True)
    invoice_number = models.CharField(max_length=64, blank=True)
    invoice_date = models.DateField(null=True, blank=True)
    file = models.FileField(upload_to="invoices/")
    raw_text = models.TextField(blank=True)
    status = models.CharField(
        max_length=16, choices=InvoiceStatus.choices, default=InvoiceStatus.UPLOADED
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_invoices",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # Parser diagnostics for the review UI: {"ocr_used": bool, "table_found":
    # bool, "warnings": [str, ...]}.
    parse_meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Lieferantenrechnung"
        verbose_name_plural = "Lieferantenrechnungen"

    def __str__(self):
        return f"{self.supplier_name or 'Rechnung'} {self.invoice_number}".strip()


class InvoiceLineKind(models.TextChoices):
    STOCK = "stock", "Bestand"
    FEE = "fee", "Gebühr"
    META = "meta", "Info"
    FREE = "free", "Gratis"
    DEPOSIT = "deposit", "Leergut / Pfand"


class InvoiceLine(TimeStampedModel):
    """One parsed position of an invoice — editable in the review step before
    it is posted to the stock ledger."""

    invoice = models.ForeignKey(
        SupplierInvoice, on_delete=models.CASCADE, related_name="lines"
    )
    position = models.PositiveIntegerField(default=0)
    raw_description = models.CharField(max_length=255)
    gebinde = models.CharField(max_length=64, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    unit_ek_price = models.DecimalField(
        max_digits=10, decimal_places=4, null=True, blank=True
    )
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_code = models.CharField(max_length=8, blank=True)
    kind = models.CharField(
        max_length=12, choices=InvoiceLineKind.choices, default=InvoiceLineKind.STOCK
    )
    # Whether this line should be posted to stock on confirmation.
    include = models.BooleanField(default=True)
    matched_item = models.ForeignKey(
        StockItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_lines",
    )
    # If set (and no matched_item), a new StockItem is created on confirm.
    new_item_name = models.CharField(max_length=160, blank=True)
    # Parser plausibility flags, e.g. ["sum_mismatch", "no_price"] — shown as
    # warnings in the review UI so wrong numbers never slip through silently.
    parse_flags = models.JSONField(default=list, blank=True)
    posted = models.BooleanField(default=False)
    movement = models.ForeignKey(
        StockMovement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_line",
    )

    class Meta:
        ordering = ["position"]
        verbose_name = "Rechnungsposition"
        verbose_name_plural = "Rechnungspositionen"
