"""Admin dashboard: one aggregated snapshot for the Übersicht tab.

Read-only, derived live from the source ledgers — bar orders, tally entries,
payment requests, payments and stock movements. One request instead of six so
the dashboard renders in a single round trip.
"""

from datetime import timedelta
from decimal import Decimal

from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.bar.models import Order, OrderState
from apps.inventory.models import StockItem
from apps.members.models import PaymentRequest, PaymentRequestState, TallyEntry
from apps.payments.models import Payment

LOW_STOCK_THRESHOLD = Decimal("10")


def _money(value) -> str:
    """Consistent 2-decimal money strings (SQLite drops trailing zeros)."""
    return str(Decimal(value or 0).quantize(Decimal("0.01")))


class DashboardView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        now = timezone.now()
        today = timezone.localdate()  # local calendar day, not the UTC date
        week_ago = now - timedelta(days=6)

        # --- Bar revenue (submitted orders only) --------------------------
        submitted = Order.objects.filter(state=OrderState.SUBMITTED)
        revenue_today = submitted.filter(created_at__date=today).aggregate(
            s=Sum("total")
        )["s"] or Decimal("0.00")
        revenue_week = submitted.filter(created_at__gte=week_ago).aggregate(
            s=Sum("total")
        )["s"] or Decimal("0.00")

        by_day_rows = (
            submitted.filter(created_at__gte=week_ago)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(total=Sum("total"))
        )
        totals_by_day = {r["day"]: r["total"] for r in by_day_rows}
        revenue_by_day = [
            {
                "day": str(d),
                "total": _money(totals_by_day.get(d)),
            }
            for d in (today - timedelta(days=i) for i in range(6, -1, -1))
        ]

        # --- Strichliste --------------------------------------------------
        open_tally = TallyEntry.objects.filter(settled_at__isnull=True).aggregate(
            s=Sum("amount")
        )["s"] or Decimal("0.00")
        open_tally_members = (
            TallyEntry.objects.filter(settled_at__isnull=True)
            .values("member")
            .distinct()
            .count()
        )

        pending = [
            {
                "id": str(p.id),
                "member": str(p.member.user),
                "amount": _money(p.amount),
                "requested_at": p.created_at.isoformat(),
            }
            for p in PaymentRequest.objects.filter(
                state=PaymentRequestState.PENDING
            ).select_related("member__user")[:8]
        ]

        # --- Inventar -----------------------------------------------------
        items = StockItem.objects.annotate(
            balance=Coalesce(
                Sum("movements__delta_qty"),
                Value(0, output_field=DecimalField(max_digits=14, decimal_places=3)),
            )
        )
        stock_value = items.filter(last_ek_price__isnull=False).aggregate(
            v=Sum(F("balance") * F("last_ek_price"))
        )["v"] or Decimal("0.00")
        low_stock = [
            {"id": i.id, "name": i.name, "balance": str(i.balance), "unit": i.unit}
            for i in items.filter(balance__lte=LOW_STOCK_THRESHOLD).order_by(
                "balance"
            )[:8]
        ]

        # --- Letzte Zahlungen ----------------------------------------------
        last_payments = [
            {
                "id": str(p.id),
                "amount": _money(p.amount),
                "provider": p.get_provider_display(),
                "confirmed_by": str(p.confirmed_by) if p.confirmed_by else None,
                "created_at": p.created_at.isoformat(),
            }
            for p in Payment.objects.select_related("confirmed_by")[:5]
        ]

        return Response(
            {
                "revenue_today": _money(revenue_today),
                "revenue_week": _money(revenue_week),
                "revenue_by_day": revenue_by_day,
                "orders_today": submitted.filter(created_at__date=today).count(),
                "open_tally_total": _money(open_tally),
                "open_tally_members": open_tally_members,
                "pending_requests": pending,
                "stock_value": _money(stock_value),
                "low_stock": low_stock,
                "last_payments": last_payments,
                "generated_at": now.isoformat(),
            }
        )
