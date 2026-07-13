from django.contrib import admin

from .models import InvoiceLine, StockItem, StockMovement, SupplierInvoice


@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "unit", "product")
    search_fields = ("name", "sku")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("item", "delta_qty", "reason", "actor", "occurred_at")
    list_filter = ("reason",)
    date_hierarchy = "occurred_at"


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0


@admin.register(SupplierInvoice)
class SupplierInvoiceAdmin(admin.ModelAdmin):
    list_display = ("supplier_name", "invoice_number", "invoice_date", "status", "created_at")
    list_filter = ("status",)
    date_hierarchy = "created_at"
    inlines = [InvoiceLineInline]
