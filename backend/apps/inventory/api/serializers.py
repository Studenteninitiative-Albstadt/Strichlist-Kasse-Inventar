from decimal import Decimal

from rest_framework import serializers

from apps.inventory.models import InvoiceLine, StockItem, SupplierInvoice


class StockItemSerializer(serializers.ModelSerializer):
    balance = serializers.DecimalField(
        max_digits=14, decimal_places=3, read_only=True
    )
    value = serializers.SerializerMethodField()
    container_size_ml = serializers.SerializerMethodField()
    crate_size = serializers.SerializerMethodField()
    serving_size_ml = serializers.SerializerMethodField()

    class Meta:
        model = StockItem
        fields = [
            "id", "name", "unit", "sku", "last_ek_price", "balance", "value",
            "container_size_ml", "crate_size", "serving_size_ml",
        ]

    def get_value(self, obj):
        bal = getattr(obj, "balance", None)
        if bal is None or obj.last_ek_price is None:
            return None
        return str((bal * obj.last_ek_price).quantize(Decimal("0.01")))

    def get_container_size_ml(self, obj):
        return obj.product.container_size_ml if obj.product else None

    def get_crate_size(self, obj):
        return obj.product.crate_size if obj.product else None

    def get_serving_size_ml(self, obj):
        return obj.product.serving_size_ml if obj.product else None


class InvoiceLineSerializer(serializers.ModelSerializer):
    matched_item_name = serializers.CharField(
        source="matched_item.name", default=None, read_only=True
    )

    class Meta:
        model = InvoiceLine
        fields = [
            "id", "position", "raw_description", "gebinde", "quantity",
            "unit_ek_price", "line_total", "tax_code", "kind", "include",
            "matched_item", "matched_item_name", "new_item_name", "posted",
            "parse_flags",
        ]
        read_only_fields = [
            "position", "raw_description", "gebinde", "line_total",
            "tax_code", "posted", "matched_item_name", "parse_flags",
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    stock_total = serializers.SerializerMethodField()

    class Meta:
        model = SupplierInvoice
        fields = [
            "id", "supplier_name", "invoice_number", "invoice_date", "status",
            "created_at", "confirmed_at", "lines", "stock_total", "parse_meta",
        ]

    def get_stock_total(self, obj):
        total = sum(
            (line.line_total for line in obj.lines.all() if line.include),
            Decimal("0"),
        )
        return str(total)


class InvoiceListSerializer(serializers.ModelSerializer):
    line_count = serializers.IntegerField(source="lines.count", read_only=True)

    class Meta:
        model = SupplierInvoice
        fields = [
            "id", "supplier_name", "invoice_number", "invoice_date",
            "status", "created_at", "line_count",
        ]
