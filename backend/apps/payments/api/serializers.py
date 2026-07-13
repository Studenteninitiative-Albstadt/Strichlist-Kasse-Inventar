from rest_framework import serializers

from apps.payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    initiated_by = serializers.SerializerMethodField()
    confirmed_by = serializers.SerializerMethodField()
    provider_label = serializers.CharField(
        source="get_provider_display", read_only=True
    )
    state_label = serializers.CharField(source="get_state_display", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "amount",
            "currency",
            "provider",
            "provider_label",
            "provider_ref",
            "state",
            "state_label",
            "initiated_by",
            "confirmed_by",
            "order",
            "payment_request",
            "created_at",
        ]

    def get_initiated_by(self, obj) -> str | None:
        return str(obj.initiated_by) if obj.initiated_by else None

    def get_confirmed_by(self, obj) -> str | None:
        return str(obj.confirmed_by) if obj.confirmed_by else None
