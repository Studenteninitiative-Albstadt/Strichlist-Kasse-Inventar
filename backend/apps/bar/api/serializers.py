from django.utils import timezone
from rest_framework import serializers

from apps.bar.models import OrderState


class OrderListSerializer(serializers.Serializer):
    """Read-only summary of a recent order for listing / monitoring."""

    id = serializers.UUIDField()
    staff = serializers.CharField(source="staff.username")
    state = serializers.CharField()
    total = serializers.DecimalField(max_digits=10, decimal_places=2)
    submitted_at = serializers.DateTimeField()
    edit_deadline = serializers.DateTimeField(allow_null=True)
    line_count = serializers.SerializerMethodField()
    can_void = serializers.SerializerMethodField()

    def get_line_count(self, obj):
        # Use prefetched/annotated count when available, else fall back.
        count = getattr(obj, "line_count", None)
        if count is not None:
            return count
        return obj.lines.count()

    def get_can_void(self, obj):
        return (
            obj.state == OrderState.SUBMITTED
            and obj.edit_deadline is not None
            and timezone.now() <= obj.edit_deadline
        )


class OrderLineInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(required=False)
    spirit_id = serializers.IntegerField(required=False)
    mixer_id = serializers.IntegerField(required=False)
    is_wildcard = serializers.BooleanField(required=False, default=False)
    label = serializers.CharField(required=False, allow_blank=True, default="")
    quantity = serializers.IntegerField(min_value=1, default=1)
    # Only used (and required) for wildcard lines; catalog prices are resolved
    # server-side and never trusted from the client.
    unit_price = serializers.DecimalField(
        max_digits=8, decimal_places=2, required=False
    )

    def validate(self, data):
        if data.get("is_wildcard"):
            if data.get("unit_price") is None:
                raise serializers.ValidationError(
                    "Wildcard-Position braucht einen unit_price."
                )
        elif not data.get("product_id") and not data.get("spirit_id"):
            raise serializers.ValidationError(
                "product_id oder spirit_id (Longdrink) erforderlich."
            )
        return data


class OrderCreateSerializer(serializers.Serializer):
    event_id = serializers.IntegerField(required=False)
    lines = OrderLineInputSerializer(many=True)

    def validate_lines(self, value):
        if not value:
            raise serializers.ValidationError("Mindestens eine Position erforderlich.")
        return value


class OrderLineSerializer(serializers.Serializer):
    """A single line of an order, for the expandable order detail."""

    label = serializers.CharField()
    quantity = serializers.IntegerField()
    unit_price = serializers.DecimalField(max_digits=8, decimal_places=2)
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    is_wildcard = serializers.BooleanField()
