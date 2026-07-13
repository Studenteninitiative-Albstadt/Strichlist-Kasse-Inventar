"""DRF permissions backed by role groups (a user may hold several).

Superusers always pass. See apps.accounts.signals for the seeded groups.
"""

from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    role: str = ""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or user.has_role(self.role))
        )


class IsBarStaff(HasRole):
    role = "Bar"


class IsMemberRole(HasRole):
    role = "Mitglied"


class IsAusschuss(HasRole):
    role = "Ausschuss"


class IsAdminRole(HasRole):
    role = "Admin"
