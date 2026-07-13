"""Serializers for read-only analytics aggregations.

These are plain (non-model) serializers describing the shape of the aggregated
payloads the views assemble via the ORM. They exist for documentation/validation
parity with the rest of the API rather than to map a single model.
"""

from rest_framework import serializers


class DayBucketSerializer(serializers.Serializer):
    day = serializers.DateField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    count = serializers.IntegerField()


class ProductBucketSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(allow_null=True)
    label = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    quantity = serializers.IntegerField()


class RevenueSerializer(serializers.Serializer):
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    order_count = serializers.IntegerField()
    by_day = DayBucketSerializer(many=True)
    by_product = ProductBucketSerializer(many=True)


class TierBucketSerializer(serializers.Serializer):
    price_tier = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    count = serializers.IntegerField()


class MemberStatsSerializer(serializers.Serializer):
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    count = serializers.IntegerField()
    by_tier = TierBucketSerializer(many=True)
    by_day = DayBucketSerializer(many=True)


class EventRevenueSerializer(serializers.Serializer):
    event_id = serializers.IntegerField()
    event_name = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    order_count = serializers.IntegerField()
    top_products = ProductBucketSerializer(many=True)
