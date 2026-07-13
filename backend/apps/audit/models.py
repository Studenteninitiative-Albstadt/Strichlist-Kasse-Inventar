"""Append-only, audit-grade event log — the backbone of "everything is logged".

`AuditEvent` is the single record of who did what, when, and the before/after
state. It is append-only: updates and deletes are blocked at the model layer
(a DB-level trigger is a Phase-2 hardening, see docs/audit-and-ledger.md).
Corrections are made by writing a NEW compensating event, never by editing.
"""

from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class AuditEvent(UUIDModel):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=80, blank=True)
    entity_id = models.CharField(max_length=64, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Audit-Ereignis"
        verbose_name_plural = "Audit-Ereignisse"

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} · {self.action}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("AuditEvent ist append-only und darf nicht geändert werden.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("AuditEvent ist append-only und darf nicht gelöscht werden.")
