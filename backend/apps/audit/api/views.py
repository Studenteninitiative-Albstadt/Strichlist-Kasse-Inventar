from django.utils.dateparse import parse_datetime
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.audit.models import AuditEvent

from .serializers import AuditEventSerializer

DEFAULT_LIMIT = 100
MAX_LIMIT = 1000


def _int_param(params, key, default):
    raw = params.get(key)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value >= 0 else default


def _resolve_entity_labels(events) -> dict[tuple[str, str], str]:
    """Bulk-resolve (entity_type, entity_id) -> str(obj) for one result page.

    One query per distinct entity type. Objects that no longer exist (or types
    that don't resolve, e.g. failed logins keyed by username) simply get no
    label — the UI falls back to the raw type/id, which is exactly the
    forensic anchor the audit log guarantees.
    """
    from django.apps import apps as django_apps

    ids_by_type: dict[str, set[str]] = {}
    for e in events:
        if e.entity_type and e.entity_id:
            ids_by_type.setdefault(e.entity_type, set()).add(e.entity_id)

    labels: dict[tuple[str, str], str] = {}
    for etype, ids in ids_by_type.items():
        try:
            app_label, model_name = etype.split(".")
            model = django_apps.get_model(app_label, model_name)
            for obj in model.objects.filter(pk__in=list(ids)):
                labels[(etype, str(obj.pk))] = str(obj)
        except Exception:  # unknown type / invalid ids — fall back silently
            continue
    return labels


class AuditEventListView(APIView):
    """Read-only, admin-only listing of the append-only audit log.

    Newest first. Supports ?action=, ?entity_type=, ?actor= (username
    icontains) filters and simple ?limit=/?offset= pagination, returning
    ``{"count": <total>, "results": [...]}``.
    """

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = AuditEvent.objects.select_related("actor").order_by("-created_at")

        action = request.query_params.get("action")
        if action:
            qs = qs.filter(action=action)

        entity_type = request.query_params.get("entity_type")
        if entity_type:
            qs = qs.filter(entity_type=entity_type)

        actor = request.query_params.get("actor")
        if actor:
            qs = qs.filter(actor__username__icontains=actor)

        # Time window (ISO datetimes) — the UI defaults to the last 24 hours.
        since = parse_datetime(request.query_params.get("since") or "")
        if since:
            qs = qs.filter(created_at__gte=since)
        until = parse_datetime(request.query_params.get("until") or "")
        if until:
            qs = qs.filter(created_at__lte=until)

        count = qs.count()

        limit = _int_param(request.query_params, "limit", DEFAULT_LIMIT)
        limit = min(limit, MAX_LIMIT) if limit > 0 else DEFAULT_LIMIT
        offset = _int_param(request.query_params, "offset", 0)

        events = list(qs[offset : offset + limit])
        return Response(
            {
                "count": count,
                "results": AuditEventSerializer(
                    events,
                    many=True,
                    context={"entity_labels": _resolve_entity_labels(events)},
                ).data,
            }
        )
