"""Events / evenings — group drinks per event and review how each night went.

Orders, tallies and (optionally) movements carry an `event` FK so analytics can
slice everything "per Abend".
"""

from django.db import models

from apps.core.models import TimeStampedModel


class EventState(models.TextChoices):
    PLANNED = "planned", "Geplant"
    ACTIVE = "active", "Aktiv"
    CLOSED = "closed", "Abgeschlossen"


class Event(TimeStampedModel):
    name = models.CharField(max_length=120)
    date = models.DateField()
    # Time window of the event: everything booked in [starts_at, ends_at] —
    # bar orders AND tally strokes — is attributed to this event in the
    # analytics, without any extra tagging at the till.
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    state = models.CharField(
        max_length=16, choices=EventState.choices, default=EventState.PLANNED
    )
    note = models.TextField(blank=True)
    is_active = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date"]
        verbose_name = "Veranstaltung"
        verbose_name_plural = "Veranstaltungen"

    def __str__(self):
        return f"{self.name} ({self.date})"

    def window(self):
        """Effective [from, to] datetimes; falls back to the whole `date` day."""
        from datetime import datetime, time

        from django.utils import timezone as tz

        start = self.starts_at or tz.make_aware(datetime.combine(self.date, time.min))
        end = self.ends_at or tz.make_aware(datetime.combine(self.date, time.max))
        return start, end


class EventDrinkGroup(TimeStampedModel):
    """A set of products made available (and maybe specially priced) for an event."""

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="drink_groups"
    )
    name = models.CharField(max_length=120)
    products = models.ManyToManyField(
        "catalog.Product", blank=True, related_name="event_groups"
    )

    class Meta:
        verbose_name = "Getränkegruppe"
        verbose_name_plural = "Getränkegruppen"

    def __str__(self):
        return f"{self.event.name} · {self.name}"
