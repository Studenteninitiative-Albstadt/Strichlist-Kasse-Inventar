from django.urls import path

from .kiosk import (
    AdminKioskTokenDetailView,
    AdminKioskTokenListView,
    KioskMenuView,
)
from .views import (
    AdminCategoryDetailView,
    AdminCategoryListView,
    AdminProductDetailView,
    AdminProductListView,
    AdminProductPriceView,
    CategoryListView,
    ProductListView,
)

app_name = "catalog"

urlpatterns = [
    path("catalog/categories/", CategoryListView.as_view(), name="categories"),
    path("catalog/products/", ProductListView.as_view(), name="products"),
    path(
        "catalog/admin/categories/",
        AdminCategoryListView.as_view(),
        name="admin-categories",
    ),
    path(
        "catalog/admin/categories/<int:pk>/",
        AdminCategoryDetailView.as_view(),
        name="admin-category-detail",
    ),
    path(
        "catalog/admin/products/",
        AdminProductListView.as_view(),
        name="admin-products",
    ),
    path(
        "catalog/admin/products/<int:pk>/",
        AdminProductDetailView.as_view(),
        name="admin-product-detail",
    ),
    path(
        "catalog/admin/products/<int:pk>/prices/",
        AdminProductPriceView.as_view(),
        name="admin-product-prices",
    ),
    # Kiosk drinks menu (token-gated, no session) + admin token management
    path("catalog/kiosk/menu/", KioskMenuView.as_view(), name="kiosk-menu"),
    path(
        "catalog/admin/kiosk-tokens/",
        AdminKioskTokenListView.as_view(),
        name="admin-kiosk-tokens",
    ),
    path(
        "catalog/admin/kiosk-tokens/<int:pk>/",
        AdminKioskTokenDetailView.as_view(),
        name="admin-kiosk-token-detail",
    ),
]
