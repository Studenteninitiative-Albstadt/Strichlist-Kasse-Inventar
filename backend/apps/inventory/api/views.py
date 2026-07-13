from decimal import Decimal

from django.db import transaction
from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.audit.services import record
from apps.inventory.ingest.matcher import match_stock_item
from apps.inventory.ingest.parser import parse_invoice_pdf
from apps.inventory.models import (
    InvoiceLine,
    InvoiceStatus,
    MovementReason,
    StockItem,
    StockMovement,
    SupplierInvoice,
)

from .serializers import (
    InvoiceLineSerializer,
    InvoiceListSerializer,
    InvoiceSerializer,
    StockItemSerializer,
)


class InvoiceListCreateView(APIView):
    """GET: list invoices. POST (multipart 'file'): upload + auto-parse a PDF."""

    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        qs = SupplierInvoice.objects.all()
        return Response(InvoiceListSerializer(qs, many=True).data)

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "Keine Datei (Feld 'file')."}, status=400)

        invoice = SupplierInvoice.objects.create(
            file=upload, uploaded_by=request.user, status=InvoiceStatus.UPLOADED
        )

        with invoice.file.open("rb") as fh:
            parsed = parse_invoice_pdf(fh)

        invoice.supplier_name = request.data.get("supplier_name") or parsed.supplier_name
        invoice.invoice_number = request.data.get("invoice_number") or parsed.invoice_number
        invoice.invoice_date = parsed.invoice_date
        invoice.raw_text = parsed.raw_text
        invoice.parse_meta = {
            "ocr_used": parsed.ocr_used,
            "table_found": parsed.table_found,
            "warnings": parsed.warnings,
        }
        invoice.status = InvoiceStatus.PARSED
        invoice.save()

        for i, pl in enumerate(parsed.lines):
            qty = Decimal(str(pl.quantity or 0))
            total = Decimal(str(pl.line_total or 0))
            if qty and total:
                ek = (total / qty).quantize(Decimal("0.0001"))
            elif pl.unit_price:
                ek = Decimal(str(pl.unit_price))
            else:
                ek = None
            InvoiceLine.objects.create(
                invoice=invoice,
                position=i,
                raw_description=pl.raw_description[:255],
                gebinde=pl.gebinde[:64],
                quantity=qty,
                unit_ek_price=ek,
                line_total=total,
                tax_code=pl.tax_code[:8],
                kind=pl.kind,
                include=(pl.kind == "stock"),
                parse_flags=pl.flags,
            )

        # Auto-match parsed stock lines to existing StockItems (best-effort
        # pre-fill for the review step; the user can still override).
        stock_items = list(StockItem.objects.select_related("product"))
        for line in invoice.lines.filter(kind="stock", matched_item__isnull=True):
            match = match_stock_item(line.raw_description, stock_items)
            if match is not None:
                line.matched_item = match
                line.save(update_fields=["matched_item"])

        record(
            action="inventory.invoice.upload",
            actor=request.user,
            entity=invoice,
            after={"lines": len(parsed.lines), "supplier": invoice.supplier_name},
        )
        return Response(InvoiceSerializer(invoice).data, status=201)


class InvoiceDetailView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        invoice = get_object_or_404(SupplierInvoice, pk=pk)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceLineUpdateView(APIView):
    """Edit a parsed line during review (include, qty, EK, mapping, kind)."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def patch(self, request, pk, line_id):
        line = get_object_or_404(
            InvoiceLine.objects.select_for_update(), pk=line_id, invoice_id=pk
        )
        if line.posted:
            return Response({"detail": "Position bereits gebucht."}, status=400)
        ser = InvoiceLineSerializer(line, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)


class InvoiceConfirmView(APIView):
    """Post all included, not-yet-posted lines to the stock ledger."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        # Row lock: a double-click / two admins can't post the same lines twice.
        invoice = get_object_or_404(SupplierInvoice.objects.select_for_update(), pk=pk)
        if invoice.status == InvoiceStatus.CONFIRMED:
            return Response({"detail": "Rechnung ist bereits bestätigt."}, status=400)

        now = timezone.now()
        posted = 0
        for line in invoice.lines.select_for_update().filter(include=True, posted=False):
            item = line.matched_item
            if item is None:
                name = (line.new_item_name or line.raw_description)[:120]
                item = StockItem.objects.create(name=name)
                line.matched_item = item

            movement = StockMovement.objects.create(
                item=item,
                delta_qty=line.quantity or Decimal("0"),
                reason=MovementReason.PURCHASE,
                actor=request.user,
                unit_ek_price=line.unit_ek_price,
                occurred_at=now,
                source_type="inventory.SupplierInvoice",
                source_id=str(invoice.id),
                note=f"Rechnung {invoice.invoice_number}".strip(),
            )
            if line.unit_ek_price is not None:
                item.last_ek_price = line.unit_ek_price
                item.save(update_fields=["last_ek_price"])

            line.posted = True
            line.movement = movement
            line.save(update_fields=["matched_item", "posted", "movement"])
            posted += 1

        invoice.status = InvoiceStatus.CONFIRMED
        invoice.confirmed_at = now
        invoice.save(update_fields=["status", "confirmed_at"])

        record(
            action="inventory.invoice.confirm",
            actor=request.user,
            entity=invoice,
            after={"posted_lines": posted},
        )
        return Response({"status": invoice.status, "posted": posted})


class StockListView(APIView):
    """Current stock per item: balance = Σ movements, plus last EK and value."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = (
            StockItem.objects.select_related("product")
            .annotate(
                balance=Coalesce(
                    Sum("movements__delta_qty"),
                    Value(0, output_field=DecimalField(max_digits=14, decimal_places=3)),
                )
            )
            .order_by("name")
        )
        return Response(StockItemSerializer(qs, many=True).data)


class StockCorrectionView(APIView):
    """Manual stock correction / stocktake -> appends a movement (never edits)."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        item = get_object_or_404(StockItem, pk=pk)
        mode = request.data.get("mode", "delta")
        try:
            value = Decimal(str(request.data.get("value")))
        except Exception:
            return Response({"detail": "Feld 'value' erforderlich."}, status=400)
        note = request.data.get("note", "")

        if mode == "set":
            current = item.movements.aggregate(s=Sum("delta_qty"))["s"] or Decimal("0")
            delta = value - current
            reason = MovementReason.STOCKTAKE
        else:
            delta = value
            reason = MovementReason.CORRECTION

        StockMovement.objects.create(
            item=item,
            delta_qty=delta,
            reason=reason,
            actor=request.user,
            occurred_at=timezone.now(),
            note=note,
        )
        record(
            action="inventory.stock.correct",
            actor=request.user,
            entity=item,
            after={"delta": str(delta), "reason": reason},
        )
        return Response({"delta": str(delta), "reason": reason}, status=201)
