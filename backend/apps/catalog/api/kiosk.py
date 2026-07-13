"""Read-only drinks-menu ("Getränkekarte") for kiosk screens.

The rest of the app sits behind a session login; a wall-mounted screen instead
authenticates with an unguessable per-device token (`?key=…`) an admin creates
and can revoke. The endpoint only ever exposes drink names, prices, specials
and a sold-out marker — no money, no people.

Menu logic:
  * If an ACTIVE event has drink groups with products, the menu shows those
    groups (in their event-specific grouping). Otherwise it falls back to the
    full active catalog grouped by category.
  * `sold_out` is derived from the stock ledger (Σ movements ≤ 0) for products
    that have a linked StockItem; products without stock tracking never show
    as sold out.
"""

import secrets
from decimal import Decimal

from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.audit.services import record
from apps.catalog.models import DrinkCategory, KioskToken, Product


def _valid_token(key: str) -> KioskToken | None:
    if not key:
        return None
    for token in KioskToken.objects.filter(is_active=True):
        if secrets.compare_digest(token.token, key):
            return token
    return None


def _sold_out_ids() -> set[int]:
    """Product IDs whose linked stock item balance is ≤ 0."""
    from apps.inventory.models import StockItem

    rows = (
        StockItem.objects.filter(product__isnull=False)
        .annotate(
            balance=Coalesce(
                Sum("movements__delta_qty"),
                Value(0, output_field=DecimalField(max_digits=14, decimal_places=3)),
            )
        )
        .values_list("product_id", "balance")
    )
    return {pid for pid, balance in rows if balance <= Decimal("0")}


def _product_entry(product: Product, sold_out: set[int]) -> dict:
    price = product.current_price
    return {
        "id": product.id,
        "name": product.name,
        "price": str(price.amount) if price else None,
        "is_special": product.is_special,
        "sold_out": product.id in sold_out,
        "image": product.image.url if product.image else None,
    }


class KioskMenuView(APIView):
    """GET /api/catalog/kiosk/menu/?key=… — the current drinks menu."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "kiosk"

    def get(self, request):
        token = _valid_token(request.query_params.get("key", ""))
        if token is None:
            return Response({"detail": "Ungültiger Kiosk-Schlüssel."}, status=403)
        KioskToken.objects.filter(pk=token.pk).update(last_used_at=timezone.now())

        sold_out = _sold_out_ids()

        # Active event with drink groups -> event menu, otherwise full catalog.
        from apps.events.models import Event, EventState

        event = Event.objects.filter(state=EventState.ACTIVE).first()
        sections: list[dict] = []
        event_payload = None
        if event is not None:
            event_payload = {"name": event.name, "date": str(event.date)}
            for group in event.drink_groups.prefetch_related("products__prices"):
                products = [
                    _product_entry(p, sold_out)
                    for p in group.products.filter(is_active=True)
                ]
                if products:
                    sections.append({"name": group.name, "products": products})

        if not sections:
            for category in DrinkCategory.objects.filter(is_active=True):
                products = [
                    _product_entry(p, sold_out)
                    for p in category.products.filter(is_active=True).prefetch_related(
                        "prices"
                    )
                ]
                if products:
                    sections.append({"name": category.name, "products": products})

        return Response(
            {
                "event": event_payload,
                "sections": sections,
                "generated_at": timezone.now().isoformat(),
            }
        )


class AdminKioskTokenListView(APIView):
    """Manage kiosk links (admin): list existing + create new."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        return Response(
            [
                {
                    "id": t.id,
                    "label": t.label,
                    "token": t.token,
                    "is_active": t.is_active,
                    "last_used_at": t.last_used_at,
                    "created_at": t.created_at,
                }
                for t in KioskToken.objects.all()
            ]
        )

    def post(self, request):
        token = KioskToken.objects.create(
            label=(request.data.get("label") or "")[:120]
        )
        record(
            action="catalog.kiosk_token.create",
            actor=request.user,
            entity=token,
            after={"label": token.label},
        )
        return Response(
            {"id": token.id, "label": token.label, "token": token.token}, status=201
        )


class AdminKioskTokenDetailView(APIView):
    """Revoke (delete) a kiosk link."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def delete(self, request, pk):
        try:
            token = KioskToken.objects.get(pk=pk)
        except KioskToken.DoesNotExist:
            return Response(status=404)
        record(
            action="catalog.kiosk_token.revoke",
            actor=request.user,
            entity=token,
            before={"label": token.label},
        )
        token.delete()
        return Response(status=204)
