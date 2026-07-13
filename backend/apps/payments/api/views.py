"""Read-only payment ledger API (admin).

Payments are *created* by their originating flows (four-eyes settlement, later
SumUp) — never via this API. This endpoint exists for the Kassenprüfung: one
place to see every money movement with filters.
"""

from django.db.models import Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.payments.models import Payment

from .serializers import PaymentSerializer

MAX_LIMIT = 200


class PaymentListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = Payment.objects.select_related(
            "initiated_by", "confirmed_by"
        ).order_by("-created_at")

        provider = request.query_params.get("provider")
        if provider:
            qs = qs.filter(provider=provider)
        state = request.query_params.get("state")
        if state:
            qs = qs.filter(state=state)
        date_from = request.query_params.get("from")
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        date_to = request.query_params.get("to")
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        total = qs.aggregate(s=Sum("amount"))["s"] or 0
        try:
            limit = min(int(request.query_params.get("limit", 100)), MAX_LIMIT)
            offset = max(int(request.query_params.get("offset", 0)), 0)
        except ValueError:
            limit, offset = 100, 0

        return Response(
            {
                "count": qs.count(),
                "total": str(total),
                "results": PaymentSerializer(qs[offset : offset + limit], many=True).data,
            }
        )
