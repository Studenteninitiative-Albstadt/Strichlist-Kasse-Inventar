"""Audit list API: entity labels, before/after payloads, permissions."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.audit.services import record
from apps.members.models import MemberProfile, TallyEntry

pytestmark = pytest.mark.django_db


def make_user(username, group):
    user = get_user_model().objects.create_user(username=username, password="x")
    user.groups.add(Group.objects.get(name=group))
    return user


def test_audit_list_is_admin_only():
    member = make_user("m", "Mitglied")
    c = APIClient()
    c.force_login(member)
    assert c.get("/api/audit/events/").status_code == 403


def test_events_carry_labels_and_before_after():
    admin = make_user("a", "Admin")
    member = make_user("moritz", "Mitglied")
    profile = MemberProfile.objects.create(user=member)
    entry = TallyEntry.objects.create(
        member=profile, price_tier="tier_2", quantity=1, amount=Decimal("2.00")
    )
    record(
        action="member.tally.add",
        actor=member,
        entity=entry,
        after={"tier": "tier_2", "amount": "2.00"},
        ip_address="10.0.0.7",
    )

    c = APIClient()
    c.force_login(admin)
    data = c.get("/api/audit/events/").json()
    ev = next(e for e in data["results"] if e["action"] == "member.tally.add")

    # Human-readable object name instead of a bare UUID …
    assert ev["entity_label"] == "Strich 2.00 € · moritz"
    # … while the forensic reference stays available:
    assert ev["entity_type"] == "members.TallyEntry"
    assert ev["entity_id"] == str(entry.pk)
    # The who-did-what detail is exposed now:
    assert ev["after"] == {"tier": "tier_2", "amount": "2.00"}
    assert ev["actor"] == "moritz"
    assert ev["ip_address"] == "10.0.0.7"


def test_label_falls_back_to_none_for_deleted_objects():
    admin = make_user("a2", "Admin")
    record(
        action="catalog.kiosk_token.revoke",
        entity_type="catalog.KioskToken",
        entity_id="999999",  # no longer exists
        before={"label": "TV Bar"},
    )
    c = APIClient()
    c.force_login(admin)
    data = c.get("/api/audit/events/").json()
    ev = next(e for e in data["results"] if e["action"] == "catalog.kiosk_token.revoke")
    assert ev["entity_label"] is None  # UI falls back to type + id
    assert ev["before"] == {"label": "TV Bar"}
