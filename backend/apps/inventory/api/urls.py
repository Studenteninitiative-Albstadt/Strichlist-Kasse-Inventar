from django.urls import path

from .views import (
    InvoiceConfirmView,
    InvoiceDetailView,
    InvoiceLineUpdateView,
    InvoiceListCreateView,
    StockCorrectionView,
    StockListView,
)

app_name = "inventory"

urlpatterns = [
    path("inventory/invoices/", InvoiceListCreateView.as_view(), name="invoices"),
    path("inventory/invoices/<int:pk>/", InvoiceDetailView.as_view(), name="invoice-detail"),
    path(
        "inventory/invoices/<int:pk>/lines/<int:line_id>/",
        InvoiceLineUpdateView.as_view(),
        name="invoice-line",
    ),
    path(
        "inventory/invoices/<int:pk>/confirm/",
        InvoiceConfirmView.as_view(),
        name="invoice-confirm",
    ),
    path("inventory/stock/", StockListView.as_view(), name="stock"),
    path("inventory/stock/<int:pk>/correct/", StockCorrectionView.as_view(), name="stock-correct"),
]
