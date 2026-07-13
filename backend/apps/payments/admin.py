from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "amount", "currency", "provider", "state", "created_at")
    list_filter = ("provider", "state")
    date_hierarchy = "created_at"
