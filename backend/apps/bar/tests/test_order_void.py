"""Order void rules: 30s window for bar staff, admin override afterwards."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditEvent
from apps.bar.models import Order, OrderState

pytestmark = pytest.mark.django_db


def make_user(username, group):
    user = get_user_model().objects.create_user(username=username, password="x")
    user.groups.add(Group.objects.get(name=group))
    return user


def make_order(staff, *, seconds_until_deadline: int) -> Order:
    now = timezone.now()
    return Order.objects.create(
        staff=staff,
        state=OrderState.SUBMITTED,
        submitted_at=now,
        edit_deadline=now + timedelta(seconds=seconds_until_deadline),
        total=Decimal("7.50"),
    )


def client_for(user) -> APIClient:
    c = APIClient()
    c.force_login(user)
    return c


def test_staff_can_void_own_order_within_window():
    staff = make_user("bar1", "Bar")
    order = make_order(staff, seconds_until_deadline=30)
    r = client_for(staff).post(f"/api/bar/orders/{order.id}/void/")
    assert r.status_code == 200
    order.refresh_from_db()
    assert order.state == OrderState.VOIDED


def test_staff_cannot_void_after_window():
    staff = make_user("bar2", "Bar")
    order = make_order(staff, seconds_until_deadline=-60)  # expired
    r = client_for(staff).post(f"/api/bar/orders/{order.id}/void/")
    assert r.status_code == 400
    order.refresh_from_db()
    assert order.state == OrderState.SUBMITTED


def test_admin_can_void_after_window_and_it_is_audited():
    staff = make_user("bar3", "Bar")
    admin = make_user("chef", "Admin")
    order = make_order(staff, seconds_until_deadline=-3600)  # an hour ago

    r = client_for(admin).post(f"/api/bar/orders/{order.id}/void/")
    assert r.status_code == 200, r.content
    order.refresh_from_db()
    assert order.state == OrderState.VOIDED

    ev = AuditEvent.objects.get(action="bar.order.void", entity_id=str(order.id))
    assert ev.after["admin_void"] is True
    assert ev.actor == admin


def test_double_void_is_rejected():
    staff = make_user("bar4", "Bar")
    admin = make_user("chef2", "Admin")
    order = make_order(staff, seconds_until_deadline=30)
    ca = client_for(admin)
    assert ca.post(f"/api/bar/orders/{order.id}/void/").status_code == 200
    assert ca.post(f"/api/bar/orders/{order.id}/void/").status_code == 400


def test_foreign_member_cannot_void():
    staff = make_user("bar5", "Bar")
    member = make_user("m5", "Mitglied")
    order = make_order(staff, seconds_until_deadline=30)
    r = client_for(member).post(f"/api/bar/orders/{order.id}/void/")
    assert r.status_code == 403
    order.refresh_from_db()
    assert order.state == OrderState.SUBMITTED
