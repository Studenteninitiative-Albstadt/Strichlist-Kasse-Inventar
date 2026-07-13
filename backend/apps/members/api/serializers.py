from rest_framework import serializers

from apps.core.models import PriceTier
from apps.members.models import PaymentRequest, TallyEntry


class TallyEntrySerializer(serializers.ModelSerializer):
    product = serializers.CharField(source="product.name", default=None, read_only=True)
    is_reversal = serializers.SerializerMethodField()
    is_reversed = serializers.SerializerMethodField()

    class Meta:
        model = TallyEntry
        fields = [
            "id",
            "price_tier",
            "quantity",
            "amount",
            "product",
            "settled_at",
            "created_at",
            "is_reversal",
            "is_reversed",
        ]

    def get_is_reversal(self, obj) -> bool:
        return obj.reverses_id is not None

    def get_is_reversed(self, obj) -> bool:
        # Cheap when the queryset prefetches `reversed_by`; falls back to a query.
        try:
            return obj.reversed_by is not None
        except TallyEntry.reversed_by.RelatedObjectDoesNotExist:
            return False


class AddStrokeSerializer(serializers.Serializer):
    price_tier = serializers.ChoiceField(choices=PriceTier.values)
    quantity = serializers.IntegerField(min_value=1, default=1)
    product_id = serializers.IntegerField(required=False)


class PaymentRequestSerializer(serializers.ModelSerializer):
    """Pending requests as seen by potential confirmers (four-eyes queue)."""

    member = serializers.SerializerMethodField()
    requested_by = serializers.SerializerMethodField()
    confirmer = serializers.SerializerMethodField()

    class Meta:
        model = PaymentRequest
        fields = [
            "id",
            "member",
            "amount",
            "state",
            "requested_by",
            "confirmer",
            "created_at",
        ]

    def get_member(self, obj) -> str:
        return str(obj.member.user)

    def get_requested_by(self, obj) -> str:
        return str(obj.requested_by)

    def get_confirmer(self, obj) -> str | None:
        return str(obj.confirmer) if obj.confirmer else None


class MemberBalanceSerializer(serializers.Serializer):
    """Admin member list: member identity + their current open balance."""

    id = serializers.IntegerField()
    user_id = serializers.IntegerField(source="user.id")
    username = serializers.CharField(source="user.username")
    display_name = serializers.CharField(source="user.display_name")
    open_balance = serializers.DecimalField(max_digits=12, decimal_places=2)
    open_count = serializers.IntegerField()


class TallyCorrectSerializer(serializers.Serializer):
    """Admin correction of a member's tally.

    Two append-only safe modes:
      - mode="adjust": append a new adjusting TallyEntry with a signed `amount`
        (e.g. -2.50 to credit, +1.00 to debit). Original strokes are untouched.
      - mode="settle": stamp all currently-open entries as settled (settled_at=now)
        without creating a payment, e.g. a manual cash settlement / write-off.
    """

    mode = serializers.ChoiceField(choices=["adjust", "settle"])
    amount = serializers.DecimalField(
        max_digits=8, decimal_places=2, required=False
    )
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate(self, data):
        if data["mode"] == "adjust" and data.get("amount") is None:
            raise serializers.ValidationError(
                {"amount": "Betrag ist für mode='adjust' erforderlich."}
            )
        return data
