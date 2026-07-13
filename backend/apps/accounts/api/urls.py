from django.urls import path

from .views import (
    AdminUserDetailView,
    AdminUserListView,
    LoginView,
    LogoutView,
    MeView,
    RoleListView,
    TOTPEnrollView,
    TOTPStatusView,
    TOTPVerifyView,
    TrustedDeviceDetailView,
    TrustedDeviceListView,
)

app_name = "accounts"

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/me/", MeView.as_view(), name="me"),
    # TOTP enrollment (current authenticated user)
    path("auth/totp/enroll/", TOTPEnrollView.as_view(), name="totp-enroll"),
    path("auth/totp/verify/", TOTPVerifyView.as_view(), name="totp-verify"),
    path("auth/totp/status/", TOTPStatusView.as_view(), name="totp-status"),
    # Trusted devices (current authenticated user)
    path("auth/devices/", TrustedDeviceListView.as_view(), name="devices"),
    path(
        "auth/devices/<int:pk>/",
        TrustedDeviceDetailView.as_view(),
        name="device-detail",
    ),
    # Admin user / member management
    path("users/", AdminUserListView.as_view(), name="users"),
    path("users/<int:pk>/", AdminUserDetailView.as_view(), name="user-detail"),
    path("roles/", RoleListView.as_view(), name="roles"),
]
