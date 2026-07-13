"""Production settings."""

from .base import *  # noqa: F401,F403

DEBUG = False

# --- HTTPS / cookie hardening (TLS terminates at nginx) ---------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_SSL_REDIRECT = False  # nginx already redirects http->https

X_FRAME_OPTIONS = "DENY"

# Django admin requires a TOTP token in production (OTPAdminSite, wired in
# config/urls.py). Admins enroll their authenticator via the SPA first.
ADMIN_OTP_ENFORCED = True

# ALLOWED_HOSTS and CSRF_TRUSTED_ORIGINS come from the environment in prod.
