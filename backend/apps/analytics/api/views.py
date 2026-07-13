"""Read-only aggregation endpoints.

All numbers are derived live from the source ledgers (`bar.Order` /
`bar.OrderLine` for cash revenue, `members.TallyEntry` for the Strichliste) via
ORM aggregation — nothing here mutates state, so no audit records are written.
"""

from datetime import datetime
from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsMemberRole
from apps.bar.models import Order, OrderLine, OrderState
from apps.events.models import Event
from apps.members.models import MemberProfile, TallyEntry

from .serializers import (
    EventRevenueSerializer,
    MemberStatsSerializer,
    RevenueSerializer,
)

ZERO = Value(Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))


def _parse_date(value):
    """Parse an ISO date string (YYYY-MM-DD); return None if absent/invalid."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _line_label(line):
    """Human-readable label for an order line, mirroring how bar builds it."""
    if line.get("product__name"):
        return line["product__name"]
    if line.get("label"):
        return line["label"]
    return "Sonstiges"


class RevenueView(APIView):
    """GET /analytics/revenue/ — total cash revenue with day & product breakdown.

    Optional filters: ?event=<id>&from=<ISO date>&to=<ISO date> (inclusive,
    matched against the order's submitted_at date).
    """

    permission_classes = [IsAdminRole]

    def get(self, request):
        orders = Order.objects.filter(state=OrderState.SUBMITTED)

        event = request.query_params.get("event")
        if event:
            orders = orders.filter(event_id=event)
        date_from = _parse_date(request.query_params.get("from"))
        if date_from:
            orders = orders.filter(submitted_at__date__gte=date_from)
        date_to = _parse_date(request.query_params.get("to"))
        if date_to:
            orders = orders.filter(submitted_at__date__lte=date_to)

        totals = orders.aggregate(
            total=Coalesce(Sum("total"), ZERO),
            order_count=Count("id"),
        )

        by_day = list(
            orders.annotate(day=TruncDate("submitted_at"))
            .values("day")
            .annotate(total=Coalesce(Sum("total"), ZERO), count=Count("id"))
            .order_by("day")
        )

        lines = OrderLine.objects.filter(order__in=orders)
        by_product = list(
            lines.values("product_id", "product__name", "label")
            .annotate(
                total=Coalesce(Sum("line_total"), ZERO),
                quantity=Coalesce(Sum("quantity"), Value(0)),
            )
            .order_by("-total")
        )
        by_product = [
            {
                "product_id": row["product_id"],
                "label": _line_label(row),
                "total": row["total"],
                "quantity": row["quantity"],
            }
            for row in by_product
        ]

        payload = {
            "total": totals["total"],
            "order_count": totals["order_count"],
            "by_day": by_day,
            "by_product": by_product,
        }
        return Response(RevenueSerializer(payload).data)


class MyStatsView(APIView):
    """GET /analytics/me/ — the logged-in member's own tally stats.

    Totals plus breakdowns by price tier and by day, for member-facing charts.
    """

    permission_classes = [IsMemberRole]

    def get(self, request):
        profile = MemberProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)

        entries = TallyEntry.objects.filter(member=profile)

        totals = entries.aggregate(
            total=Coalesce(Sum("amount"), ZERO),
            count=Coalesce(Sum("quantity"), Value(0)),
        )

        by_tier = list(
            entries.values("price_tier")
            .annotate(
                total=Coalesce(Sum("amount"), ZERO),
                count=Coalesce(Sum("quantity"), Value(0)),
            )
            .order_by("price_tier")
        )

        by_day = list(
            entries.annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(
                total=Coalesce(Sum("amount"), ZERO),
                count=Coalesce(Sum("quantity"), Value(0)),
            )
            .order_by("day")
        )

        payload = {
            "total": totals["total"],
            "count": totals["count"],
            "by_tier": by_tier,
            "by_day": by_day,
        }
        return Response(MemberStatsSerializer(payload).data)


class EventRevenueView(APIView):
    """GET /analytics/events/<id>/ — per-event revenue, order count, top products."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        try:
            event = Event.objects.get(pk=pk)
        except Event.DoesNotExist:
            raise NotFound("Veranstaltung nicht gefunden.")

        orders = Order.objects.filter(
            state=OrderState.SUBMITTED, event_id=event.pk
        )
        totals = orders.aggregate(
            total=Coalesce(Sum("total"), ZERO),
            order_count=Count("id"),
        )

        lines = OrderLine.objects.filter(order__in=orders)
        top_products = list(
            lines.values("product_id", "product__name", "label")
            .annotate(
                total=Coalesce(Sum("line_total"), ZERO),
                quantity=Coalesce(Sum("quantity"), Value(0)),
            )
            .order_by("-total")[:10]
        )
        top_products = [
            {
                "product_id": row["product_id"],
                "label": _line_label(row),
                "total": row["total"],
                "quantity": row["quantity"],
            }
            for row in top_products
        ]

        payload = {
            "event_id": event.pk,
            "event_name": event.name,
            "total": totals["total"],
            "order_count": totals["order_count"],
            "top_products": top_products,
        }
        return Response(EventRevenueSerializer(payload).data)
