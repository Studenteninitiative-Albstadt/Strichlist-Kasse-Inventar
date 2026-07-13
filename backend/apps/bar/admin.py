from django.contrib import admin

from .models import Order, OrderLine


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "staff", "state", "total", "submitted_at", "event")
    list_filter = ("state", "event")
    date_hierarchy = "created_at"
    inlines = [OrderLineInline]
