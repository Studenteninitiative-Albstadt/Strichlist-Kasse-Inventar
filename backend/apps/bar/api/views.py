from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.bar.models import Order, OrderLine, OrderState
from apps.catalog.models import Product
from apps.inventory.models import MovementReason, StockMovement

from .serializers import (
    OrderCreateSerializer,
    OrderLineSerializer,
    OrderListSerializer,
)

EDIT_WINDOW_SECONDS = 30


def _is_bar_staff(request) -> bool:
    user = request.user
    return bool(
        user and user.is_authenticated and (user.is_superuser or user.has_role("Bar"))
    )


def _is_admin(request) -> bool:
    user = request.user
    return bool(
        user and user.is_authenticated and (user.is_superuser or user.has_role("Admin"))
    )


def _is_bar_or_admin(request) -> bool:
    return _is_bar_staff(request) or _is_admin(request)


class OrderCreateView(APIView):
    """Bar orders endpoint.

    POST submits an order (Bar staff only): persists order + lines, deducts
    stock, writes audit — all in one transaction, with a server-side 30s edit
    window. GET lists recent orders for the till display / monitoring (Bar staff
    or admins), with ?mine=1 and ?event=<id> filters.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _is_bar_or_admin(request):
            raise PermissionDenied("Nur Bar-Personal oder Admins.")

        qs = (
            Order.objects.select_related("staff")
            .annotate(line_count=Count("lines"))
            .order_by("-created_at")
        )

        if request.query_params.get("mine") == "1":
            qs = qs.filter(staff=request.user)

        event = request.query_params.get("event")
        if event:
            qs = qs.filter(event_id=event)

        data = OrderListSerializer(qs, many=True).data
        return Response(data)

    @transaction.atomic
    def post(self, request):
        if not _is_bar_staff(request):
            raise PermissionDenied("Nur Bar-Personal.")
        ser = OrderCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        now = timezone.now()
        order = Order.objects.create(
            staff=request.user,
            state=OrderState.SUBMITTED,
            submitted_at=now,
            edit_deadline=now + timedelta(seconds=EDIT_WINDOW_SECONDS),
            event_id=data.get("event_id"),
            total=0,
        )

        total = Decimal("0.00")
        for line in data["lines"]:
            total += _create_line(order, line, request.user, now)

        order.total = total
        order.save(update_fields=["total"])

        record(
            action="bar.order.submit",
            actor=request.user,
            entity=order,
            after={"total": str(total), "lines": len(data["lines"])},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        return Response(
            {"id": str(order.id), "total": str(total), "state": order.state},
            status=201,
        )


class OrderVoidView(APIView):
    """Void (Storno) an order — never delete or edit it.

    Two paths:
      * Bar staff may void their own order within the 30s edit window (typo
        protection at the till).
      * Admins may void ANY submitted order at any time (e.g. a mistake noticed
        the day after) — the audit event marks it as an admin void.

    Compensating CORRECTION movements reverse each SALE movement; the order row
    itself only changes state. Nothing is ever deleted.
    """

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, order_id):
        order = get_object_or_404(
            Order.objects.select_for_update(), id=order_id
        )

        is_admin = _is_admin(request)
        if not (order.staff_id == request.user.id or is_admin):
            raise PermissionDenied("Nur der erfassende Mitarbeiter oder ein Admin.")

        now = timezone.now()
        if order.state != OrderState.SUBMITTED:
            raise ValidationError("Bestellung ist nicht gebucht (bereits storniert?).")
        within_window = order.edit_deadline is not None and now <= order.edit_deadline
        if not within_window and not is_admin:
            raise ValidationError(
                "Edit-Fenster abgelaufen — nur ein Admin kann jetzt noch stornieren."
            )

        before = {"state": order.state, "total": str(order.total)}
        admin_void = not within_window  # after the window it is always an admin

        order.state = OrderState.VOIDED
        order.save(update_fields=["state"])

        sale_movements = StockMovement.objects.filter(
            source_type="bar.Order",
            source_id=str(order.id),
            reason=MovementReason.SALE,
        )
        reversed_count = 0
        for mv in sale_movements:
            StockMovement.objects.create(
                item=mv.item,
                delta_qty=mv.delta_qty * -1,
                reason=MovementReason.CORRECTION,
                actor=request.user,
                occurred_at=now,
                note="Storno",
                source_type="bar.Order",
                source_id=str(order.id),
            )
            reversed_count += 1

        record(
            action="bar.order.void",
            actor=request.user,
            entity=order,
            before=before,
            after={
                "state": order.state,
                "reversed_movements": reversed_count,
                "admin_void": admin_void,
            },
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        return Response({"id": str(order.id), "state": order.state})


class OrderDetailView(APIView):
    """Order detail including its line positions (for the expandable history)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        if not _is_bar_or_admin(request):
            raise PermissionDenied("Nur Bar-Personal oder Admins.")
        order = get_object_or_404(
            Order.objects.select_related("staff").prefetch_related("lines"),
            id=order_id,
        )
        return Response(
            {
                "id": str(order.id),
                "staff": order.staff.username if order.staff else None,
                "state": order.state,
                "total": str(order.total),
                "submitted_at": order.submitted_at,
                "lines": OrderLineSerializer(order.lines.all(), many=True).data,
            }
        )


def _create_line(order, line, user, now) -> Decimal:
    qty = line["quantity"]
    product = spirit = mixer = None
    is_wildcard = bool(line.get("is_wildcard"))

    if is_wildcard:
        unit = line["unit_price"]
        label = line.get("label") or "Sonstiges"
    elif line.get("spirit_id"):
        spirit = _get_product(line["spirit_id"])
        mixer = _get_product(line["mixer_id"]) if line.get("mixer_id") else None
        unit = _price_of(spirit)
        label = spirit.name + (f" + {mixer.name}" if mixer else "")
    else:
        product = _get_product(line["product_id"])
        unit = _price_of(product)
        label = product.name

    line_total = unit * qty
    OrderLine.objects.create(
        order=order,
        product=product,
        is_wildcard=is_wildcard,
        label=label,
        spirit=spirit,
        mixer=mixer,
        quantity=qty,
        unit_price=unit,
        line_total=line_total,
    )

    for consumed in (product, spirit, mixer):
        _deduct_stock(consumed, qty, user, order, now)

    return line_total


def _get_product(pk) -> Product:
    try:
        return Product.objects.get(id=pk, is_active=True)
    except Product.DoesNotExist:
        raise ValidationError(f"Produkt {pk} nicht gefunden.")


def _price_of(product) -> Decimal:
    price = product.current_price
    if price is None:
        raise ValidationError(f"Kein gültiger Preis für {product.name}.")
    return price.amount


def _deduct_stock(product, qty, user, order, now):
    if product is None:
        return
    try:
        stock_item = product.stock_item
    except ObjectDoesNotExist:
        return
    # VK-unit -> bottles: whole bottle (beer) or a fraction (e.g. 2cl from 0.7 l).
    consumed = (Decimal(qty) * product.bottles_per_sale).quantize(Decimal("0.001"))
    StockMovement.objects.create(
        item=stock_item,
        delta_qty=consumed * -1,
        reason=MovementReason.SALE,
        actor=user,
        occurred_at=now,
        source_type="bar.Order",
        source_id=str(order.id),
    )


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
