from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.audit.services import record
from apps.events.models import Event, EventDrinkGroup

from .serializers import EventDrinkGroupSerializer, EventSerializer


def _client_ip(request):
    return request.META.get("REMOTE_ADDR")


class EventListCreateView(APIView):
    """List all events or create a new one (Admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        events = Event.objects.all()
        return Response(EventSerializer(events, many=True).data)

    def post(self, request):
        ser = EventSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        event = ser.save()
        record(
            action="event.create",
            actor=request.user,
            entity=event,
            after=EventSerializer(event).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(EventSerializer(event).data, status=201)


class EventDetailView(APIView):
    """Retrieve, update or delete a single event (Admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        return Response(EventSerializer(event).data)

    def patch(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        before = EventSerializer(event).data
        ser = EventSerializer(event, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        event = ser.save()
        record(
            action="event.update",
            actor=request.user,
            entity=event,
            before=before,
            after=EventSerializer(event).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(EventSerializer(event).data)

    def delete(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        before = EventSerializer(event).data
        record(
            action="event.delete",
            actor=request.user,
            entity=event,
            before=before,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        event.delete()
        return Response(status=204)


class EventActivateView(APIView):
    """Mark an event active and deactivate all others (Admin only)."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        Event.objects.exclude(pk=event.pk).filter(is_active=True).update(
            is_active=False
        )
        event.is_active = True
        event.save(update_fields=["is_active"])
        record(
            action="event.activate",
            actor=request.user,
            entity=event,
            after={"is_active": True},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(EventSerializer(event).data)


class EventActiveView(APIView):
    """Return the currently active event, or null (any authenticated user)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        event = Event.objects.filter(is_active=True).first()
        if event is None:
            return Response(None)
        return Response(EventSerializer(event).data)


class EventGroupListCreateView(APIView):
    """List or create drink groups for an event (Admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        groups = event.drink_groups.all()
        return Response(EventDrinkGroupSerializer(groups, many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        ser = EventDrinkGroupSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        group = ser.save(event=event)
        record(
            action="event.group.create",
            actor=request.user,
            entity=group,
            after=EventDrinkGroupSerializer(group).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(EventDrinkGroupSerializer(group).data, status=201)


class EventGroupDetailView(APIView):
    """Update or delete a single drink group of an event (Admin only)."""

    permission_classes = [IsAdminRole]

    def _get_group(self, pk, gid):
        return get_object_or_404(EventDrinkGroup, pk=gid, event_id=pk)

    @transaction.atomic
    def patch(self, request, pk, gid):
        group = self._get_group(pk, gid)
        before = EventDrinkGroupSerializer(group).data
        ser = EventDrinkGroupSerializer(group, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        group = ser.save()
        record(
            action="event.group.update",
            actor=request.user,
            entity=group,
            before=before,
            after=EventDrinkGroupSerializer(group).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(EventDrinkGroupSerializer(group).data)

    def delete(self, request, pk, gid):
        group = self._get_group(pk, gid)
        before = EventDrinkGroupSerializer(group).data
        record(
            action="event.group.delete",
            actor=request.user,
            entity=group,
            before=before,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        group.delete()
        return Response(status=204)
