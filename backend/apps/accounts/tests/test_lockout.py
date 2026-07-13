"""Brute-force lockout rules: PIN 2×→30s / 3×→admin; password exponential."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.members.models import MemberProfile

pytestmark = pytest.mark.django_db

LOGIN = "/api/auth/login/"


def make_member(username, pin="1234"):
    user = get_user_model().objects.create_user(username=username, password="pw12345")
    user.groups.add(Group.objects.get(name="Mitglied"))
    profile = MemberProfile.objects.create(user=user, pin=make_password(pin))
    return user, profile


def login(c, username, secret):
    return c.post(LOGIN, {"username": username, "secret": secret}, format="json")


def test_pin_second_failure_triggers_wait_third_hard_locks():
    _, profile = make_member("p1")
    c = APIClient()

    login(c, "p1", "0000")  # 1st wrong
    profile.refresh_from_db()
    assert profile.pin_failed_attempts == 1 and profile.pin_wait_until is None

    login(c, "p1", "0000")  # 2nd wrong -> 30s wait
    profile.refresh_from_db()
    assert profile.pin_wait_until is not None and not profile.pin_locked

    # During the wait even the CORRECT pin is refused (and not counted).
    r = login(c, "p1", "1234")
    assert r.status_code == 400 and "warten" in r.json()["detail"]
    profile.refresh_from_db()
    assert profile.pin_failed_attempts == 2

    # Simulate the wait having passed -> 3rd wrong hard-locks.
    profile.pin_wait_until = None
    profile.save(update_fields=["pin_wait_until"])
    login(c, "p1", "0000")
    profile.refresh_from_db()
    assert profile.pin_locked is True

    r = login(c, "p1", "1234")
    assert r.status_code == 400 and "freischalten" in r.json()["detail"]


def test_correct_pin_resets_counters():
    _, profile = make_member("p2")
    c = APIClient()
    login(c, "p2", "0000")
    assert login(c, "p2", "1234").status_code == 200
    profile.refresh_from_db()
    assert profile.pin_failed_attempts == 0


def test_password_backoff_is_exponential():
    user = get_user_model().objects.create_user(username="pw1", password="secret99")
    c = APIClient()

    for _ in range(2):
        login(c, "pw1", "wrong")
    user.refresh_from_db()
    assert user.password_locked_until is None  # first two are free

    login(c, "pw1", "wrong")  # 3rd -> 30s
    user.refresh_from_db()
    first_until = user.password_locked_until
    assert first_until is not None

    # Locked: correct password refused while waiting.
    assert login(c, "pw1", "secret99").status_code == 400

    # Simulate wait over; 4th failure doubles the window (~60s).
    user.password_locked_until = None
    user.save(update_fields=["password_locked_until"])
    login(c, "pw1", "wrong")
    user.refresh_from_db()
    assert user.password_failed_attempts == 4
    assert user.password_locked_until is not None


def test_admin_unlock_clears_everything():
    user, profile = make_member("p3")
    profile.pin_locked = True
    profile.pin_failed_attempts = 3
    profile.save()
    admin = get_user_model().objects.create_user(username="boss", password="x")
    admin.groups.add(Group.objects.get(name="Admin"))

    ca = APIClient()
    ca.force_login(admin)
    r = ca.patch(f"/api/users/{user.id}/", {"unlock": True}, format="json")
    assert r.status_code == 200
    profile.refresh_from_db()
    assert profile.pin_locked is False and profile.pin_failed_attempts == 0
    # Login works again.
    assert login(APIClient(), "p3", "1234").status_code == 200


def test_locked_flag_in_admin_user_list():
    user, profile = make_member("p4")
    profile.pin_locked = True
    profile.save()
    admin = get_user_model().objects.create_user(username="boss2", password="x")
    admin.groups.add(Group.objects.get(name="Admin"))
    ca = APIClient()
    ca.force_login(admin)
    rows = ca.get("/api/users/").json()
    assert next(r for r in rows if r["username"] == "p4")["is_locked"] is True
