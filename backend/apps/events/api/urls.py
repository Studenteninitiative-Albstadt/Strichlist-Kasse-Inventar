from django.urls import path

from .views import (
    EventActivateView,
    EventActiveView,
    EventDetailView,
    EventGroupDetailView,
    EventGroupListCreateView,
    EventListCreateView,
)

app_name = "events"

urlpatterns = [
    path("events/", EventListCreateView.as_view(), name="event-list"),
    path("events/active/", EventActiveView.as_view(), name="event-active"),
    path("events/<int:pk>/", EventDetailView.as_view(), name="event-detail"),
    path(
        "events/<int:pk>/activate/",
        EventActivateView.as_view(),
        name="event-activate",
    ),
    path(
        "events/<int:pk>/groups/",
        EventGroupListCreateView.as_view(),
        name="event-group-list",
    ),
    path(
        "events/<int:pk>/groups/<int:gid>/",
        EventGroupDetailView.as_view(),
        name="event-group-detail",
    ),
]
