"""Login flow tests: password/PIN + TOTP second factor + trusted devices."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from apps.accounts.models import TrustedDevice

pytestmark = pytest.mark.django_db

DEVICE_COOKIE = "sia_device"


def make_user(username="u1", password="pw12345", *, group=None):
    user = get_user_model().objects.create_user(username=username, password=password)
    if group:
        user.groups.add(Group.objects.get(name=group))
    return user


def enroll_totp(user) -> TOTPDevice:
    return TOTPDevice.objects.create(user=user, name="default", confirmed=True)


def valid_token(device: TOTPDevice) -> str:
    return f"{totp(device.bin_key, step=device.step, digits=device.digits):06d}"


def test_login_without_totp_succeeds():
    make_user("plain")
    c = APIClient()
    r = c.post("/api/auth/login/", {"username": "plain", "secret": "pw12345"}, format="json")
    assert r.status_code == 200
    assert r.json()["username"] == "plain"


def test_login_with_totp_requires_second_factor():
    user = make_user("totpuser")
    enroll_totp(user)
    c = APIClient()
    r = c.post(
        "/api/auth/login/", {"username": "totpuser", "secret": "pw12345"}, format="json"
    )
    assert r.status_code == 200
    assert r.json() == {"totp_required": True}
    # First factor alone must NOT create a session.
    assert c.get("/api/auth/me/").status_code == 401


def test_login_with_wrong_otp_fails():
    user = make_user("totpuser2")
    enroll_totp(user)
    c = APIClient()
    r = c.post(
        "/api/auth/login/",
        {"username": "totpuser2", "secret": "pw12345", "otp": "000000"},
        format="json",
    )
    assert r.status_code == 400


def test_login_with_valid_otp_and_remember_sets_device_cookie():
    user = make_user("totpuser3")
    device = enroll_totp(user)
    c = APIClient()
    r = c.post(
        "/api/auth/login/",
        {
            "username": "totpuser3",
            "secret": "pw12345",
            "otp": valid_token(device),
            "remember_device": True,
        },
        format="json",
    )
    assert r.status_code == 200, r.content
    assert r.json()["username"] == "totpuser3"
    assert DEVICE_COOKIE in r.cookies
    assert TrustedDevice.objects.filter(user=user).count() == 1
    # Raw token is never stored.
    raw = r.cookies[DEVICE_COOKIE].value
    assert not TrustedDevice.objects.filter(token_hash=raw).exists()


def test_trusted_device_skips_otp_on_next_login():
    user = make_user("totpuser4")
    device = enroll_totp(user)
    c = APIClient()
    c.post(
        "/api/auth/login/",
        {
            "username": "totpuser4",
            "secret": "pw12345",
            "otp": valid_token(device),
            "remember_device": True,
        },
        format="json",
    )
    c.post("/api/auth/logout/")

    # Same client keeps the device cookie -> no OTP challenge.
    r = c.post(
        "/api/auth/login/", {"username": "totpuser4", "secret": "pw12345"}, format="json"
    )
    assert r.status_code == 200
    assert r.json().get("totp_required") is None
    assert r.json()["username"] == "totpuser4"


def test_device_list_and_revoke():
    user = make_user("totpuser5")
    device = enroll_totp(user)
    c = APIClient()
    c.post(
        "/api/auth/login/",
        {
            "username": "totpuser5",
            "secret": "pw12345",
            "otp": valid_token(device),
            "remember_device": True,
        },
        format="json",
    )
    devices = c.get("/api/auth/devices/").json()
    assert len(devices) == 1 and devices[0]["current"] is True

    r = c.delete(f"/api/auth/devices/{devices[0]['id']}/")
    assert r.status_code == 204
    assert TrustedDevice.objects.filter(user=user).count() == 0


def test_payments_endpoint_is_admin_only():
    member = make_user("m", group="Mitglied")
    admin = make_user("a", group="Admin")
    cm, ca = APIClient(), APIClient()
    cm.force_login(member)
    ca.force_login(admin)
    assert cm.get("/api/payments/").status_code == 403
    r = ca.get("/api/payments/")
    assert r.status_code == 200
    assert r.json()["count"] == 0
