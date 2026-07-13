from rest_framework import serializers

from apps.audit.models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    """Read-only view of an append-only audit event.

    `entity_label` is a human-readable name for the referenced object,
    bulk-resolved by the view (context["entity_labels"]). It is None when the
    object no longer exists — the raw entity_type/entity_id then remain the
    forensic reference.
    """

    actor = serializers.CharField(source="actor.username", read_only=True, default=None)
    entity_label = serializers.SerializerMethodField()

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "created_at",
            "actor",
            "action",
            "entity_type",
            "entity_id",
            "entity_label",
            "before",
            "after",
            "ip_address",
            "user_agent",
        ]
        read_only_fields = fields

    def get_entity_label(self, obj) -> str | None:
        labels = self.context.get("entity_labels", {})
        return labels.get((obj.entity_type, obj.entity_id))
