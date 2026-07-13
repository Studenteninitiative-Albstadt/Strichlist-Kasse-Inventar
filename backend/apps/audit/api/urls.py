from django.urls import path

from .views import AuditEventListView

app_name = "audit"

urlpatterns = [
    path("audit/events/", AuditEventListView.as_view(), name="events"),
]
