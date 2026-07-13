"""Admin dashboard endpoint: permissions + payload shape + basic numbers."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from apps.inventory.models import MovementReason, StockItem, StockMovement
from apps.members.models import MemberProfile, TallyEntry

pytestmark = pytest.mark.django_db


def make_user(username, group):
    user = get_user_model().objects.create_user(username=username, password="x")
    user.groups.add(Group.objects.get(name=group))
    return user


def test_dashboard_is_admin_only():
    member = make_user("m1", "Mitglied")
    c = APIClient()
    c.force_login(member)
    assert c.get("/api/analytics/dashboard/").status_code == 403


def test_dashboard_shape_and_numbers():
    admin = make_user("a1", "Admin")
    member = make_user("m2", "Mitglied")
    profile = MemberProfile.objects.create(user=member)
    TallyEntry.objects.create(
        member=profile, price_tier="tier_2", quantity=1, amount=Decimal("2.00")
    )

    item = StockItem.objects.create(name="Hirsch Helles", last_ek_price=Decimal("0.84"))
    StockMovement.objects.create(
        item=item,
        delta_qty=Decimal("5"),
        reason=MovementReason.PURCHASE,
        occurred_at=timezone.now(),
    )

    c = APIClient()
    c.force_login(admin)
    r = c.get("/api/analytics/dashboard/")
    assert r.status_code == 200
    data = r.json()

    assert data["open_tally_total"] == "2.00"
    assert data["open_tally_members"] == 1
    assert len(data["revenue_by_day"]) == 7
    assert Decimal(data["stock_value"]) == Decimal("4.20")  # 5 × 0.84
    # 5 ≤ 10 -> shows up as low stock
    assert any(i["name"] == "Hirsch Helles" for i in data["low_stock"])
    assert data["pending_requests"] == []
    assert data["last_payments"] == []
