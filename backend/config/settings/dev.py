"""Development settings."""

from .base import *  # noqa: F401,F403

DEBUG = True

# Permissive in dev; tightened via env in prod.
ALLOWED_HOSTS = ["*"]

# Cookies sent over plain HTTP in dev.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Helpful default so the Vite dev server (5173) can talk to the API.
CSRF_TRUSTED_ORIGINS = list(
    {
        *CSRF_TRUSTED_ORIGINS,  # noqa: F405
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
)
