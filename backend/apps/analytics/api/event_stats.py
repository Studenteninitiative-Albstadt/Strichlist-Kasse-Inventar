"""Per-event analytics: everything booked inside the event's time window.

Attribution is purely by time — bar orders (submitted) and tally strokes whose
timestamp falls into [starts_at, ends_at] belong to the event. No tagging at
the till required. Reversals (tally undos) net out automatically because their
negative amounts fall into the same window.
"""

from decimal import Decimal

from django.db.models import Count, F, Sum, Value
from django.db.models.functions import Coalesce, TruncHour
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.bar.models import Order, OrderLine, OrderState
from apps.events.models import Event
from apps.members.models import TallyEntry

TIER_LABELS = {
    "tier_1": "Strichliste 1 €",
    "tier_2": "Strichliste 2 €",
}


def _money(value) -> str:
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


class EventStatsView(APIView):
    """GET /api/analytics/events/<pk>/ — full evening review for one event."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        start, end = event.window()

        # --- Bar (POS) ------------------------------------------------------
        orders = Order.objects.filter(
            state=OrderState.SUBMITTED,
            submitted_at__gte=start,
            submitted_at__lte=end,
        )
        bar_total = orders.aggregate(s=Sum("total"))["s"] or Decimal("0.00")
        bar_orders = orders.count()

        # --- Strichliste (members) -------------------------------------------
        tally = TallyEntry.objects.filter(created_at__gte=start, created_at__lte=end)
        tally_total = tally.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
        # Strokes = real entries that were not undone (reversal pairs excluded).
        strokes = (
            tally.filter(reverses__isnull=True, reversed_by__isnull=True).aggregate(
                n=Sum("quantity")
            )["n"]
            or 0
        )

        # --- Hourly timeline (peak hours) ------------------------------------
        bar_by_hour = {
            r["hour"]: r["total"]
            for r in orders.annotate(hour=TruncHour("submitted_at"))
            .values("hour")
            .annotate(total=Sum("total"))
        }
        tally_by_hour = {
            r["hour"]: r["total"]
            for r in tally.annotate(hour=TruncHour("created_at"))
            .values("hour")
            .annotate(total=Sum("amount"))
        }
        hours = sorted(set(bar_by_hour) | set(tally_by_hour))
        hourly = [
            {
                "hour": h.isoformat(),
                "bar": _money(bar_by_hour.get(h)),
                "tally": _money(tally_by_hour.get(h)),
            }
            for h in hours
        ]

        # --- Drinks ranking ---------------------------------------------------
        # Bar: group by line label (covers products, longdrinks and wildcards).
        drinks: dict[str, dict] = {}
        bar_lines = (
            OrderLine.objects.filter(order__in=orders)
            .annotate(drink=Coalesce(F("label"), F("product__name"), Value("Sonstiges")))
            .values("drink")
            .annotate(qty=Sum("quantity"))
        )
        for row in bar_lines:
            name = row["drink"] or "Sonstiges"
            drinks.setdefault(name, {"name": name, "bar_qty": 0, "tally_qty": 0})
            drinks[name]["bar_qty"] += row["qty"] or 0

        # Tally: by product when set, otherwise by price tier.
        tally_rows = (
            tally.filter(reverses__isnull=True, reversed_by__isnull=True)
            .values("product__name", "price_tier")
            .annotate(qty=Sum("quantity"), n=Count("id"))
        )
        for row in tally_rows:
            name = row["product__name"] or TIER_LABELS.get(
                row["price_tier"], row["price_tier"]
            )
            drinks.setdefault(name, {"name": name, "bar_qty": 0, "tally_qty": 0})
            drinks[name]["tally_qty"] += row["qty"] or 0

        ranking = sorted(
            drinks.values(), key=lambda d: d["bar_qty"] + d["tally_qty"], reverse=True
        )

        return Response(
            {
                "event": {
                    "id": event.id,
                    "name": event.name,
                    "date": str(event.date),
                    "state": event.state,
                },
                "window": {"from": start.isoformat(), "to": end.isoformat()},
                "bar": {"total": _money(bar_total), "orders": bar_orders},
                "tally": {"total": _money(tally_total), "strokes": strokes},
                "hourly": hourly,
                "drinks": ranking,
            }
        )
