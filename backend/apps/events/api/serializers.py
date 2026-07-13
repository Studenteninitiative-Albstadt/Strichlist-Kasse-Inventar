from rest_framework import serializers

from apps.catalog.models import Product
from apps.events.models import Event, EventDrinkGroup


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = [
            "id", "name", "date", "starts_at", "ends_at",
            "state", "note", "is_active",
        ]
        read_only_fields = ["is_active"]


class EventDrinkGroupSerializer(serializers.ModelSerializer):
    products = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), many=True, required=False
    )

    class Meta:
        model = EventDrinkGroup
        fields = ["id", "event", "name", "products"]
        read_only_fields = ["event"]
