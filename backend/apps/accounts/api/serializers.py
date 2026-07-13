from rest_framework import serializers

from apps.accounts.models import User


class UserMeSerializer(serializers.ModelSerializer):
    """The identity payload the SPA hydrates from (GET /api/auth/me/)."""

    role_names = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "kind", "is_superuser", "role_names"]

    def get_role_names(self, obj) -> list[str]:
        return obj.role_names


class AdminUserSerializer(serializers.ModelSerializer):
    """Read view for admin user management."""

    role_names = serializers.SerializerMethodField()
    is_locked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "display_name",
            "kind",
            "is_active",
            "role_names",
            "is_locked",
        ]
        read_only_fields = fields

    def get_role_names(self, obj) -> list[str]:
        return obj.role_names

    def get_is_locked(self, obj) -> bool:
        from apps.accounts.lockout import is_locked

        return is_locked(obj)


class AdminUserCreateSerializer(serializers.Serializer):
    """Input for creating a user (with optional password/PIN/roles)."""

    username = serializers.CharField(max_length=150)
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    kind = serializers.ChoiceField(choices=User._meta.get_field("kind").choices)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    pin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    roles = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )

    def validate_username(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Ein Benutzername ist erforderlich.")
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Benutzername bereits vergeben.")
        return value


class AdminUserUpdateSerializer(serializers.Serializer):
    """Input for updating a user (all fields optional / partial)."""

    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    kind = serializers.ChoiceField(
        choices=User._meta.get_field("kind").choices, required=False
    )
    is_active = serializers.BooleanField(required=False)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    pin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    roles = serializers.ListField(
        child=serializers.CharField(), required=False
    )
    # Admin action: clear all lockout counters (PIN hard lock + password backoff).
    unlock = serializers.BooleanField(required=False, write_only=True)


class TOTPEnrollResponseSerializer(serializers.Serializer):
    """Response shape for POST /auth/totp/enroll/."""

    config_url = serializers.CharField()
    secret = serializers.CharField()


class TOTPVerifySerializer(serializers.Serializer):
    """Input for POST /auth/totp/verify/."""

    token = serializers.CharField()
