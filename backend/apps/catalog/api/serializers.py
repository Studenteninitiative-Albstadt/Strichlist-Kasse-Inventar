from rest_framework import serializers

from apps.catalog.models import DrinkCategory, Price, Product


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DrinkCategory
        fields = ["id", "name", "slug", "sort_order"]


class ProductSerializer(serializers.ModelSerializer):
    price = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "name", "category", "role", "is_special", "price", "image"]

    def get_price(self, obj) -> str | None:
        p = obj.current_price
        return str(p.amount) if p else None

    def get_image(self, obj) -> str | None:
        return obj.image.url if obj.image else None


class AdminCategorySerializer(serializers.ModelSerializer):
    """Full read/write category record for admin CRUD."""

    class Meta:
        model = DrinkCategory
        fields = ["id", "name", "slug", "sort_order", "is_active"]


class AdminProductSerializer(serializers.ModelSerializer):
    """Full read/write product record for admin CRUD (supports image upload)."""

    image = serializers.ImageField(required=False, allow_null=True)
    current_price = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "category",
            "role",
            "is_special",
            "is_active",
            "container_size_ml",
            "crate_size",
            "serving_size_ml",
            "image",
            "current_price",
        ]

    def get_current_price(self, obj) -> str | None:
        price = obj.current_price
        return str(price.amount) if price else None


class AdminPriceSerializer(serializers.ModelSerializer):
    """Read-only view of a price-history row."""

    class Meta:
        model = Price
        fields = ["id", "amount", "valid_from", "valid_to"]
        read_only_fields = fields


class AdminPriceCreateSerializer(serializers.Serializer):
    """Input for creating a new price; valid_from defaults to now in the view."""

    amount = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=0)
