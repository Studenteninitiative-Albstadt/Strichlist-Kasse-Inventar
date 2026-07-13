from django.contrib import admin

from .models import Event, EventDrinkGroup


class EventDrinkGroupInline(admin.TabularInline):
    model = EventDrinkGroup
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "state")
    list_filter = ("state",)
    date_hierarchy = "date"
    inlines = [EventDrinkGroupInline]
