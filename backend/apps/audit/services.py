"""The single write path into the audit log.

Every domain app calls `audit.record(...)` instead of creating AuditEvent rows
directly, so the contract (entity labelling, truncation) stays in one place.
"""

from __future__ import annotations


def record(
    *,
    action: str,
    actor=None,
    entity=None,
    entity_type: str = "",
    entity_id: str = "",
    before=None,
    after=None,
    ip_address=None,
    user_agent: str = "",
):
    """Append an immutable audit event and return it.

    Pass `entity` (any model instance) to auto-derive `entity_type`/`entity_id`,
    or set them explicitly.
    """
    from .models import AuditEvent

    if entity is not None:
        entity_type = entity_type or f"{entity._meta.app_label}.{entity.__class__.__name__}"
        entity_id = entity_id or str(entity.pk)

    return AuditEvent.objects.create(
        action=action,
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        before=before,
        after=after,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:300],
    )
