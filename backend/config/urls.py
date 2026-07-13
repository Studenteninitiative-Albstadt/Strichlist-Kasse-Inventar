"""Root URL configuration.

Everything under /api/ is the SPA-facing REST API; /admin/ is the Django admin.
Each app contributes its routes via apps.<app>.api.urls (added as they grow).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

# In production the Django admin additionally asks for the TOTP token of an
# enrolled authenticator (django-otp). Enrollment happens via the SPA.
if getattr(settings, "ADMIN_OTP_ENFORCED", False):
    from django_otp.admin import OTPAdminSite

    admin.site.__class__ = OTPAdminSite

urlpatterns = [
    path("admin/", admin.site.urls),
    # --- API ---------------------------------------------------------------
    path("api/", include("apps.core.api.urls")),
    path("api/", include("apps.accounts.api.urls")),
    path("api/", include("apps.catalog.api.urls")),
    path("api/", include("apps.bar.api.urls")),
    path("api/", include("apps.members.api.urls")),
    path("api/", include("apps.inventory.api.urls")),
    path("api/", include("apps.events.api.urls")),
    path("api/", include("apps.analytics.api.urls")),
    path("api/", include("apps.audit.api.urls")),
    path("api/", include("apps.payments.api.urls")),
]

# Development only: uploaded media + API self-documentation. Neither is exposed
# on a production deployment (nginx serves /media/; no public schema).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path(
            "api/docs/",
            SpectacularSwaggerView.as_view(url_name="schema"),
            name="swagger-ui",
        ),
    ]
