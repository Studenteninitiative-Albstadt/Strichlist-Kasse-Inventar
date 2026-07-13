import base64
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.db import transaction
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import TrustedDevice, User, UserKind
from apps.accounts.permissions import IsAdminRole
from apps.audit.services import record
from apps.members.models import MemberProfile

from .serializers import (
    AdminUserCreateSerializer,
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    TOTPVerifySerializer,
    UserMeSerializer,
)


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class MeView(APIView):
    """Return the current session user (or 401). Also sets the CSRF cookie so the
    SPA can echo X-CSRFToken on subsequent unsafe requests."""

    permission_classes = [AllowAny]

    def get(self, request):
        get_token(request)  # ensure csrftoken cookie is set
        if not request.user.is_authenticated:
            return Response({"detail": "Nicht angemeldet."}, status=401)
        return Response(UserMeSerializer(request.user).data)


def _hash_device_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _trusted_device_for(request, user) -> TrustedDevice | None:
    """Return the valid TrustedDevice matching the request cookie, if any."""
    token = request.COOKIES.get(settings.TRUSTED_DEVICE_COOKIE_NAME)
    if not token:
        return None
    device = TrustedDevice.objects.filter(
        user=user, token_hash=_hash_device_token(token)
    ).first()
    if device is None or device.is_expired:
        return None
    return device


def _issue_trusted_device(response, user, request) -> TrustedDevice:
    """Create a TrustedDevice and set its (raw) token as an httpOnly cookie."""
    token = secrets.token_urlsafe(32)
    max_age_days = settings.TRUSTED_DEVICE_MAX_AGE_DAYS
    device = TrustedDevice.objects.create(
        user=user,
        token_hash=_hash_device_token(token),
        label=(request.META.get("HTTP_USER_AGENT", "") or "Gerät")[:120],
        last_seen_at=timezone.now(),
        expires_at=timezone.now() + timedelta(days=max_age_days),
    )
    response.set_cookie(
        settings.TRUSTED_DEVICE_COOKIE_NAME,
        token,
        max_age=max_age_days * 86400,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure(),
    )
    return device


def _has_confirmed_totp(user) -> bool:
    from django_otp.plugins.otp_totp.models import TOTPDevice

    return TOTPDevice.objects.filter(user=user, confirmed=True).exists()


class LoginView(APIView):
    """Session login via username + secret, with a TOTP second factor.

    `secret` is a password (bar staff / admin) or, as a fallback, a member's PIN.
    When the account has a confirmed TOTP device, the second factor is required
    unless the request carries a valid trusted-device cookie. Passing
    `remember_device: true` together with a valid `otp` enrolls the browser as
    a trusted device (httpOnly cookie, see docs/auth.md).
    """

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        username = (request.data.get("username") or "").strip()
        secret = request.data.get("secret") or ""
        otp = (str(request.data.get("otp") or "")).strip()
        remember = bool(request.data.get("remember_device"))

        user, lock_msg = _authenticate_with_lockout(request, username, secret)

        if user is None or not user.is_active:
            # Audit failed attempts so brute-force is visible (throttled to
            # 10/min by DRF + nginx, so this cannot flood the audit log).
            record(
                action="auth.login.fail",
                actor=None,
                entity_type="accounts.User",
                entity_id=username[:150],
                after={
                    "username": username[:150],
                    "reason": "locked" if lock_msg else "credentials",
                },
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response(
                {"detail": lock_msg or "Ungültige Zugangsdaten."}, status=400
            )

        # --- second factor -------------------------------------------------
        device_used = None
        if _has_confirmed_totp(user):
            trusted = _trusted_device_for(request, user)
            if trusted is not None:
                trusted.last_seen_at = timezone.now()
                trusted.save(update_fields=["last_seen_at"])
            elif otp:
                from django_otp import match_token

                if match_token(user, otp) is None:
                    record(
                        action="auth.login.fail",
                        actor=None,
                        entity=user,
                        after={"username": username[:150], "reason": "otp"},
                        ip_address=_client_ip(request),
                        user_agent=request.META.get("HTTP_USER_AGENT", ""),
                    )
                    return Response({"detail": "Ungültiger TOTP-Code."}, status=400)
                device_used = "otp"
            else:
                # First factor OK — ask the client for the TOTP code.
                return Response({"totp_required": True})

        login(request, user)
        get_token(request)  # refresh csrftoken cookie after session rotation

        response = Response(UserMeSerializer(user).data)
        if device_used == "otp" and remember:
            _issue_trusted_device(response, user, request)

        record(
            action="auth.login",
            actor=user,
            entity=user,
            after={"second_factor": device_used or ("trusted_device" if _has_confirmed_totp(user) else None)},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        record(
            action="auth.logout",
            actor=user,
            entity=user,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        logout(request)
        return Response(status=204)


def _authenticate_with_lockout(request, username: str, secret: str):
    """Password-or-PIN authentication with brute-force lockouts.

    Returns (user, lock_message). `user` is None on failure; `lock_message`
    carries a user-facing lockout notice when one applies (PIN wait/hard lock
    or password backoff). Wrong attempts escalate the respective counters —
    see apps.accounts.lockout for the rules.
    """
    from apps.accounts import lockout

    try:
        user_obj = User.objects.select_related("member_profile").get(
            username=username
        )
    except User.DoesNotExist:
        return None, None

    lock_msg = None
    password_checked = False

    # --- password path (skipped while in backoff) ---
    wait = lockout.password_locked(user_obj)
    if wait is not None:
        lock_msg = f"Konto vorübergehend gesperrt — bitte {wait} s warten."
    else:
        password_checked = True
        user = authenticate(request, username=username, password=secret)
        if user is not None:
            lockout.register_password_success(user)
            return user, None

    # --- PIN fallback (members) ---
    profile = getattr(user_obj, "member_profile", None)
    if profile is not None and profile.pin:
        try:
            if lockout.check_pin(profile, secret):
                # Manual login path needs an explicit backend.
                user_obj.backend = "django.contrib.auth.backends.ModelBackend"
                return user_obj, None
        except lockout.LockoutError as exc:
            lock_msg = str(exc)

    if password_checked and user_obj.has_usable_password():
        lockout.register_password_failure(user_obj)

    return None, lock_msg


# --- Trusted devices (current authenticated user) -------------------------------


class TrustedDeviceListView(APIView):
    """The current user's trusted devices (for the security panel)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        current_token = request.COOKIES.get(settings.TRUSTED_DEVICE_COOKIE_NAME)
        current_hash = _hash_device_token(current_token) if current_token else None
        devices = [
            {
                "id": d.id,
                "label": d.label,
                "last_seen_at": d.last_seen_at,
                "expires_at": d.expires_at,
                "expired": d.is_expired,
                "current": d.token_hash == current_hash,
            }
            for d in TrustedDevice.objects.filter(user=request.user).order_by(
                "-last_seen_at"
            )
        ]
        return Response(devices)


class TrustedDeviceDetailView(APIView):
    """Revoke one of the current user's trusted devices."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def delete(self, request, pk):
        device = get_object_or_404(TrustedDevice, pk=pk, user=request.user)
        record(
            action="accounts.trusted_device.revoke",
            actor=request.user,
            entity=device,
            before={"label": device.label},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        was_current = False
        token = request.COOKIES.get(settings.TRUSTED_DEVICE_COOKIE_NAME)
        if token and device.token_hash == _hash_device_token(token):
            was_current = True
        device.delete()
        response = Response(status=204)
        if was_current:
            response.delete_cookie(settings.TRUSTED_DEVICE_COOKIE_NAME)
        return response


# --- Admin user / member management -------------------------------------------


def _set_user_roles(user: User, role_names) -> None:
    """Replace the user's group membership with the named role groups."""
    groups = list(Group.objects.filter(name__in=role_names))
    user.groups.set(groups)


class AdminUserListView(APIView):
    """List all users and create new ones (admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = User.objects.all().prefetch_related("groups").order_by("username")
        return Response(AdminUserSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request):
        ser = AdminUserCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        user = User(
            username=data["username"],
            display_name=data.get("display_name", ""),
            kind=data["kind"],
        )
        password = data.get("password")
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()

        _set_user_roles(user, data.get("roles", []))

        pin = data.get("pin")
        if pin or data["kind"] == UserKind.MEMBER:
            profile, _ = MemberProfile.objects.get_or_create(user=user)
            if pin:
                profile.pin = make_password(pin)
                profile.save(update_fields=["pin"])

        record(
            action="accounts.user.create",
            actor=request.user,
            entity=user,
            after=AdminUserSerializer(user).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminUserSerializer(user).data, status=201)


class AdminUserDetailView(APIView):
    """Retrieve, update or soft-delete a single user (admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        return Response(AdminUserSerializer(user).data)

    @transaction.atomic
    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        before = AdminUserSerializer(user).data

        ser = AdminUserUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        update_fields = []
        if "display_name" in data:
            user.display_name = data["display_name"]
            update_fields.append("display_name")
        if "kind" in data:
            user.kind = data["kind"]
            update_fields.append("kind")
        if "is_active" in data:
            user.is_active = data["is_active"]
            update_fields.append("is_active")

        password = data.get("password")
        if password:
            user.set_password(password)
            update_fields.append("password")

        if update_fields:
            user.save(update_fields=update_fields)

        if "roles" in data:
            _set_user_roles(user, data["roles"])

        pin = data.get("pin")
        if pin or (data.get("kind") == UserKind.MEMBER):
            profile, _ = MemberProfile.objects.get_or_create(user=user)
            if pin:
                profile.pin = make_password(pin)
                profile.save(update_fields=["pin"])

        if data.get("unlock"):
            from apps.accounts import lockout

            lockout.unlock(user)
            record(
                action="accounts.user.unlock",
                actor=request.user,
                entity=user,
                after={"unlocked": True},
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )

        record(
            action="accounts.user.update",
            actor=request.user,
            entity=user,
            before=before,
            after=AdminUserSerializer(user).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminUserSerializer(user).data)

    @transaction.atomic
    def delete(self, request, pk):
        """Soft delete — deactivate rather than remove the row."""
        user = get_object_or_404(User, pk=pk)
        before = AdminUserSerializer(user).data
        user.is_active = False
        user.save(update_fields=["is_active"])
        record(
            action="accounts.user.delete",
            actor=request.user,
            entity=user,
            before=before,
            after=AdminUserSerializer(user).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(status=204)


class RoleListView(APIView):
    """Available role group names (admin only)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        names = list(Group.objects.values_list("name", flat=True).order_by("name"))
        return Response(names)


# --- TOTP enrollment (current authenticated user) -----------------------------


def _totp_device_model():
    from django_otp.plugins.otp_totp.models import TOTPDevice

    return TOTPDevice


def _qr_data_uri(data: str) -> str:
    """Render a QR code locally as a PNG data URI (no third-party request, so the
    TOTP secret never leaves the server-rendered page)."""
    import io

    import qrcode

    img = qrcode.make(data)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class TOTPEnrollView(APIView):
    """Create an unconfirmed TOTP device for the current user and return its
    provisioning URL + base32 secret."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        TOTPDevice = _totp_device_model()
        # Drop any prior unconfirmed device so a re-enroll starts fresh.
        TOTPDevice.objects.filter(user=request.user, confirmed=False).delete()
        device = TOTPDevice.objects.create(
            user=request.user, name="default", confirmed=False
        )
        secret = base64.b32encode(device.bin_key).decode("utf-8")
        qr = _qr_data_uri(device.config_url)
        record(
            action="accounts.totp.enroll",
            actor=request.user,
            entity=device,
            after={"confirmed": device.confirmed},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"config_url": device.config_url, "secret": secret, "qr": qr})


class TOTPVerifyView(APIView):
    """Verify a TOTP token and, on success, confirm the device."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        ser = TOTPVerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        token = ser.validated_data["token"]

        TOTPDevice = _totp_device_model()
        device = (
            TOTPDevice.objects.filter(user=request.user, confirmed=False)
            .order_by("-id")
            .first()
        )
        if device is None:
            return Response({"detail": "Kein offenes TOTP-Gerät."}, status=400)

        ok = device.verify_token(token)
        if not ok:
            record(
                action="accounts.totp.verify",
                actor=request.user,
                entity=device,
                after={"success": False},
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response({"detail": "Ungültiges Token.", "verified": False}, status=400)

        device.confirmed = True
        device.save(update_fields=["confirmed"])

        profile = getattr(request.user, "member_profile", None)
        if profile is not None:
            profile.totp_enrolled = True
            profile.save(update_fields=["totp_enrolled"])

        record(
            action="accounts.totp.verify",
            actor=request.user,
            entity=device,
            after={"success": True, "confirmed": True},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"verified": True})


class TOTPStatusView(APIView):
    """Whether the current user has a confirmed TOTP device."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        TOTPDevice = _totp_device_model()
        enrolled = TOTPDevice.objects.filter(
            user=request.user, confirmed=True
        ).exists()
        return Response({"enrolled": enrolled})
