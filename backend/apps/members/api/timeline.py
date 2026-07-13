"""Tally timeline: when was what drunk, per drink — admin AND member view.

Buckets by hour (range=24h) or day (7d/30d/all); each bucket carries counts per
"drink" — the linked product name when set, otherwise the price tier, and
"Korrektur" for admin adjustments. Undone strokes (reversal pairs) are
excluded so the graph shows real consumption.
"""

from datetime import timedelta

from django.db.models import Sum
from django.db.models.functions import TruncDay, TruncHour
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsMemberRole
from apps.members.models import MemberProfile, TallyEntry

TIER_LABELS = {
    "tier_1": "Strichliste 1 €",
    "tier_2": "Strichliste 2 €",
}

RANGES = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


def _timeline_payload(profile: MemberProfile, rng: str) -> dict:
    if rng not in RANGES and rng != "all":
        rng = "7d"

    qs = TallyEntry.objects.filter(
        member=profile,
        reverses__isnull=True,
        reversed_by__isnull=True,
    )
    if rng != "all":
        qs = qs.filter(created_at__gte=timezone.now() - RANGES[rng])

    bucket = "hour" if rng == "24h" else "day"
    trunc = TruncHour if bucket == "hour" else TruncDay

    rows = (
        qs.annotate(t=trunc("created_at"))
        .values("t", "product__name", "price_tier")
        .annotate(qty=Sum("quantity"), amount=Sum("amount"))
        .order_by("t")
    )

    def drink_name(row) -> str:
        if row["product__name"]:
            return row["product__name"]
        return TIER_LABELS.get(row["price_tier"], "Korrektur")

    points: dict = {}
    drinks: set[str] = set()
    for row in rows:
        key = row["t"].isoformat()
        name = drink_name(row)
        drinks.add(name)
        point = points.setdefault(key, {"t": key, "counts": {}, "total": 0})
        point["counts"][name] = point["counts"].get(name, 0) + (row["qty"] or 0)
        point["total"] += row["qty"] or 0

    return {
        "range": rng,
        "bucket": bucket,
        "drinks": sorted(drinks),
        "points": list(points.values()),
    }


class MemberTallyTimelineView(APIView):
    """GET /api/members/<pk>/tally/timeline/?range=24h|7d|30d|all (admin)."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        profile = get_object_or_404(MemberProfile, pk=pk)
        return Response(
            _timeline_payload(profile, request.query_params.get("range", "7d"))
        )


class MyTallyTimelineView(APIView):
    """GET /api/members/me/tally/timeline/ — the member's own consumption."""

    permission_classes = [IsMemberRole]

    def get(self, request):
        profile = MemberProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)
        return Response(
            _timeline_payload(profile, request.query_params.get("range", "7d"))
        )
