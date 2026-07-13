from django.urls import path

from .views import PaymentListView

app_name = "payments"

urlpatterns = [
    path("payments/", PaymentListView.as_view(), name="payments"),
]
