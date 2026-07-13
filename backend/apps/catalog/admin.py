from django.contrib import admin

from .models import DrinkCategory, Price, Product


class PriceInline(admin.TabularInline):
    model = Price
    extra = 0


@admin.register(DrinkCategory)
class DrinkCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "role", "is_special", "is_active")
    list_filter = ("category", "role", "is_special", "is_active")
    search_fields = ("name",)
    inlines = [PriceInline]
