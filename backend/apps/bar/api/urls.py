from django.urls import path

from .views import OrderCreateView, OrderDetailView, OrderVoidView

app_name = "bar"

urlpatterns = [
    # GET = list/monitor recent orders, POST = submit a new order.
    path("bar/orders/", OrderCreateView.as_view(), name="order-create"),
    path("bar/orders/<uuid:order_id>/", OrderDetailView.as_view(), name="order-detail"),
    path("bar/orders/<uuid:order_id>/void/", OrderVoidView.as_view(), name="order-void"),
]
