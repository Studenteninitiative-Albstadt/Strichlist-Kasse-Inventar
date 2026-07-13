"""Test settings: fast, self-contained (SQLite, weak hashing, in-memory-ish).

Used by pytest (see backend/pytest.ini) and for local tooling that shouldn't
need a running Postgres (e.g. `makemigrations`).
"""

from .base import *  # noqa: F401,F403

DEBUG = True
SECRET_KEY = "test-secret-key"  # noqa: S105 — tests only

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",  # noqa: F405
    }
}

# Argon2 is deliberately slow — use MD5 in tests for speed.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# No throttling in tests.
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": []}  # noqa: F405

MEDIA_ROOT = BASE_DIR / "test_media"  # noqa: F405
