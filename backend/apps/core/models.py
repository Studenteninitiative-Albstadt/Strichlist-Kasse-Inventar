"""Shared model primitives and enums used across the project.

These carry no business domain of their own — they are the building blocks the
other apps inherit from so behaviour (timestamps, UUID PKs, price tiers) stays
consistent and DRY.
"""

import uuid

from django.db import models


class PriceTier(models.TextChoices):
    """The two member tally price tiers.

    TIER_1 = Bier / Softdrinks (1 €), TIER_2 = Longdrinks / Spirituosen / Shots (2 €).
    Actual prices live in `catalog.Price`; this only classifies the tier.
    """

    TIER_1 = "tier_1", "Bier / Softdrinks (1 €)"
    TIER_2 = "tier_2", "Longdrinks / Spirituosen / Shots (2 €)"


class TimeStampedModel(models.Model):
    """Abstract base adding self-managed created/updated timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    """Abstract base using a non-sequential UUID primary key.

    Used for audit-relevant rows so identifiers can't be guessed/enumerated.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True
