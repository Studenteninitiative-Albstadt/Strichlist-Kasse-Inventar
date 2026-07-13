from django.contrib import admin

from .models import MemberProfile, PaymentRequest, TallyEntry


@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "totp_enrolled")
    list_filter = ("totp_enrolled",)
    search_fields = ("user__username", "user__display_name")


@admin.register(TallyEntry)
class TallyEntryAdmin(admin.ModelAdmin):
    list_display = ("member", "price_tier", "quantity", "amount", "created_at")
    list_filter = ("price_tier", "event")
    search_fields = ("member__user__username",)
    date_hierarchy = "created_at"


@admin.register(PaymentRequest)
class PaymentRequestAdmin(admin.ModelAdmin):
    list_display = ("member", "amount", "state", "requested_by", "confirmed_by", "confirmed_at")
    list_filter = ("state",)
