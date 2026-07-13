"""Event stats: time-window attribution of bar orders + tally strokes."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bar.models import Order, OrderLine, OrderState
from apps.events.models import Event
from apps.members.models import MemberProfile, TallyEntry

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    admin = get_user_model().objects.create_user(username="a", password="x")
    admin.groups.add(Group.objects.get(name="Admin"))
    c = APIClient()
    c.force_login(admin)
    return c


def test_event_stats_window_attribution(admin_client):
    now = timezone.now()
    event = Event.objects.create(
        name="Sommerfest",
        date=now.date(),
        starts_at=now - timedelta(hours=2),
        ends_at=now + timedelta(hours=2),
    )

    staff = get_user_model().objects.create_user(username="bar", password="x")
    # Inside the window:
    o1 = Order.objects.create(
        staff=staff, state=OrderState.SUBMITTED, submitted_at=now, total=Decimal("10.00")
    )
    OrderLine.objects.create(
        order=o1, label="Hirsch Helles", quantity=4,
        unit_price=Decimal("2.50"), line_total=Decimal("10.00"),
    )
    # Outside the window (yesterday) — must NOT count:
    Order.objects.create(
        staff=staff, state=OrderState.SUBMITTED,
        submitted_at=now - timedelta(days=1), total=Decimal("99.00"),
    )

    member = get_user_model().objects.create_user(username="m", password="x")
    profile = MemberProfile.objects.create(user=member)
    TallyEntry.objects.create(
        member=profile, price_tier="tier_2", quantity=1, amount=Decimal("2.00")
    )

    data = admin_client.get(f"/api/analytics/events/{event.id}/").json()

    assert data["bar"] == {"total": "10.00", "orders": 1}
    assert data["tally"] == {"total": "2.00", "strokes": 1}
    assert len(data["hourly"]) >= 1

    drinks = {d["name"]: d for d in data["drinks"]}
    assert drinks["Hirsch Helles"]["bar_qty"] == 4
    assert drinks["Strichliste 2 €"]["tally_qty"] == 1


def test_event_stats_undone_strokes_net_out(admin_client):
    now = timezone.now()
    event = Event.objects.create(
        name="Test", date=now.date(),
        starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=1),
    )
    member = get_user_model().objects.create_user(username="m2", password="x")
    profile = MemberProfile.objects.create(user=member)
    original = TallyEntry.objects.create(
        member=profile, price_tier="tier_1", quantity=1, amount=Decimal("1.00")
    )
    TallyEntry.objects.create(
        member=profile, price_tier="tier_1", quantity=1,
        amount=Decimal("-1.00"), reverses=original,
    )

    data = admin_client.get(f"/api/analytics/events/{event.id}/").json()
    assert data["tally"]["total"] == "0.00"  # net
    assert data["tally"]["strokes"] == 0  # reversal pair excluded


def test_event_stats_falls_back_to_whole_day_without_window(admin_client):
    now = timezone.now()
    # Local calendar date — around midnight the UTC date differs from Berlin.
    event = Event.objects.create(name="Alt", date=timezone.localdate())
    staff = get_user_model().objects.create_user(username="bar2", password="x")
    Order.objects.create(
        staff=staff, state=OrderState.SUBMITTED, submitted_at=now, total=Decimal("5.00")
    )
    data = admin_client.get(f"/api/analytics/events/{event.id}/").json()
    assert data["bar"]["total"] == "5.00"
