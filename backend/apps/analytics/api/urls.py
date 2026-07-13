from django.urls import path

from .dashboard import DashboardView
from .event_stats import EventStatsView
from .views import MyStatsView, RevenueView

app_name = "analytics"

urlpatterns = [
    path("analytics/dashboard/", DashboardView.as_view(), name="dashboard"),
    path("analytics/revenue/", RevenueView.as_view(), name="revenue"),
    path("analytics/me/", MyStatsView.as_view(), name="my-stats"),
    path(
        "analytics/events/<int:pk>/",
        EventStatsView.as_view(),
        name="event-stats",
    ),
]
