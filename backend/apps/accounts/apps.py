from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    verbose_name = "Accounts & Auth"

    def ready(self):
        # Connect the post_migrate role-group seeding.
        from . import signals  # noqa: F401
