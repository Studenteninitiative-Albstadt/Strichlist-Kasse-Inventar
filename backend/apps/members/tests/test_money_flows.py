"""Money-flow tests: tally undo (append-only) + four-eyes payment lifecycle.

These guard the core accounting invariants:
  * strokes are never deleted — undo books a compensating entry
  * at most one PENDING payment request per member
  * confirmation settles exactly the entries the request was based on and the
    Payment amount always equals the actually-cleared debt
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.members.models import (
    MemberProfile,
    PaymentRequest,
    PaymentRequestState,
    TallyEntry,
)
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db


# --- helpers -----------------------------------------------------------------


def make_member(username: str, *, ausschuss: bool = False):
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.create_user(username=username, password="x")
    user.groups.add(Group.objects.get(name="Mitglied"))
    if ausschuss:
        user.groups.add(Group.objects.get(name="Ausschuss"))
    profile = MemberProfile.objects.create(user=user)
    return user, profile


def client_for(user) -> APIClient:
    c = APIClient()
    c.force_login(user)
    return c


def add_stroke(client: APIClient, tier: str = "tier_1", qty: int = 1) -> dict:
    r = client.post(
        "/api/members/me/tally/", {"price_tier": tier, "quantity": qty}, format="json"
    )
    assert r.status_code == 201, r.content
    return r.json()


def open_balance(profile) -> Decimal:
    from django.db.models import Sum

    return profile.entries.filter(settled_at__isnull=True).aggregate(s=Sum("amount"))[
        "s"
    ] or Decimal("0.00")


# --- undo = compensating entry (append-only) ----------------------------------


def test_undo_creates_reversal_and_keeps_original():
    user, profile = make_member("m1")
    c = client_for(user)
    entry = add_stroke(c, "tier_2")

    r = c.post(f"/api/members/me/tally/{entry['id']}/undo/")
    assert r.status_code == 200, r.content

    # Original still exists; a reversal with the negated amount was appended.
    assert TallyEntry.objects.filter(pk=entry["id"]).exists()
    assert profile.entries.count() == 2
    reversal = profile.entries.get(reverses_id=entry["id"])
    assert reversal.amount == Decimal("-2.00")
    assert open_balance(profile) == Decimal("0.00")


def test_undo_twice_is_blocked():
    user, profile = make_member("m2")
    c = client_for(user)
    entry = add_stroke(c)
    assert c.post(f"/api/members/me/tally/{entry['id']}/undo/").status_code == 200
    r = c.post(f"/api/members/me/tally/{entry['id']}/undo/")
    assert r.status_code == 400
    assert profile.entries.count() == 2  # no second reversal


def test_undo_of_a_reversal_is_blocked():
    user, profile = make_member("m3")
    c = client_for(user)
    entry = add_stroke(c)
    c.post(f"/api/members/me/tally/{entry['id']}/undo/")
    reversal = profile.entries.get(reverses_id=entry["id"])
    r = c.post(f"/api/members/me/tally/{reversal.id}/undo/")
    assert r.status_code == 400


def test_undo_after_window_expires():
    user, profile = make_member("m4")
    c = client_for(user)
    entry = add_stroke(c)
    TallyEntry.objects.filter(pk=entry["id"]).update(
        created_at=timezone.now() - timedelta(seconds=60)
    )
    r = c.post(f"/api/members/me/tally/{entry['id']}/undo/")
    assert r.status_code == 400
    assert open_balance(profile) == Decimal("1.00")


# --- payment request lifecycle -------------------------------------------------


def test_second_pending_request_is_rejected():
    user, _ = make_member("m5")
    c = client_for(user)
    add_stroke(c)
    assert c.post("/api/members/me/pay/").status_code == 201
    r = c.post("/api/members/me/pay/")
    assert r.status_code == 400


def test_db_constraint_blocks_duplicate_pending():
    user, profile = make_member("m6")
    PaymentRequest.objects.create(
        member=profile, amount=Decimal("1.00"), requested_by=user
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        PaymentRequest.objects.create(
            member=profile, amount=Decimal("2.00"), requested_by=user
        )


def test_requester_cannot_confirm_own_request():
    user, _ = make_member("m7", ausschuss=True)  # even with the role!
    c = client_for(user)
    add_stroke(c)
    pr = c.post("/api/members/me/pay/").json()
    r = c.post(f"/api/members/payment-requests/{pr['id']}/confirm/")
    assert r.status_code == 403


def test_plain_member_cannot_confirm():
    alice, _ = make_member("alice")
    bob, _ = make_member("bob")  # no Ausschuss role
    ca, cb = client_for(alice), client_for(bob)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()
    assert cb.post(f"/api/members/payment-requests/{pr['id']}/confirm/").status_code == 403


def test_confirm_settles_only_entries_from_before_the_request():
    alice, profile = make_member("alice2")
    conf, _ = make_member("confirmer", ausschuss=True)
    set_pin(conf, "9999")
    ca, cc = client_for(alice), client_for(conf)

    add_stroke(ca, "tier_1")  # 1.00
    add_stroke(ca, "tier_2")  # 2.00
    pr = ca.post("/api/members/me/pay/").json()
    assert Decimal(pr["amount"]) == Decimal("3.00")

    # Stroke added AFTER the request must stay open.
    late = add_stroke(ca, "tier_2")
    TallyEntry.objects.filter(pk=late["id"]).update(
        created_at=timezone.now() + timedelta(seconds=1)
    )

    r = cc.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "9999"}, format="json"
    )
    assert r.status_code == 200, r.content
    assert r.json()["entries_settled"] == 2

    assert open_balance(profile) == Decimal("2.00")  # the late stroke
    payment = Payment.objects.get(payment_request_id=pr["id"])
    assert payment.amount == Decimal("3.00")


def test_confirm_recomputes_amount_after_partial_undo():
    alice, profile = make_member("alice3")
    conf, _ = make_member("confirmer2", ausschuss=True)
    set_pin(conf, "9999")
    ca, cc = client_for(alice), client_for(conf)

    e1 = add_stroke(ca, "tier_1")  # 1.00
    add_stroke(ca, "tier_2")  # 2.00
    pr = ca.post("/api/members/me/pay/").json()  # amount = 3.00

    # Undo e1 after the request was made (within the window).
    assert ca.post(f"/api/members/me/tally/{e1['id']}/undo/").status_code == 200

    r = cc.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "9999"}, format="json"
    )
    assert r.status_code == 200, r.content

    payment = Payment.objects.get(payment_request_id=pr["id"])
    assert payment.amount == Decimal("2.00")  # recomputed, not the stale 3.00
    assert open_balance(profile) == Decimal("0.00")


def test_confirm_after_full_undo_cancels_request():
    alice, profile = make_member("alice4")
    conf, _ = make_member("confirmer3", ausschuss=True)
    set_pin(conf, "9999")
    ca, cc = client_for(alice), client_for(conf)

    e1 = add_stroke(ca, "tier_1")
    pr = ca.post("/api/members/me/pay/").json()
    ca.post(f"/api/members/me/tally/{e1['id']}/undo/")

    r = cc.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "9999"}, format="json"
    )
    assert r.status_code == 200
    assert r.json()["state"] == PaymentRequestState.CANCELLED
    assert Payment.objects.count() == 0


def test_requester_can_cancel_own_pending_request():
    user, profile = make_member("m8")
    c = client_for(user)
    add_stroke(c)
    pr = c.post("/api/members/me/pay/").json()
    r = c.post(f"/api/members/payment-requests/{pr['id']}/cancel/")
    assert r.status_code == 200
    assert (
        PaymentRequest.objects.get(pk=pr["id"]).state == PaymentRequestState.CANCELLED
    )
    # After cancelling, a new request is possible again.
    assert c.post("/api/members/me/pay/").status_code == 201


# --- directed requests: chosen confirmer approves on their OWN device ----------


def test_directed_request_only_visible_and_confirmable_by_chosen_confirmer():
    alice, _ = make_member("dir1")
    chosen, _ = make_member("dir_chosen", ausschuss=True)
    set_pin(chosen, "1234")
    other, _ = make_member("dir_other", ausschuss=True)
    set_pin(other, "5678")

    ca = client_for(alice)
    add_stroke(ca, "tier_2")
    pr = ca.post(
        "/api/members/me/pay/", {"confirmer_username": "dir_chosen"}, format="json"
    ).json()
    assert pr["confirmer"] == "dir_chosen"

    # The other (authorised!) member neither sees nor may confirm it.
    co = client_for(other)
    assert pr["id"] not in [p["id"] for p in co.get("/api/members/payment-requests/").json()]
    r = co.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "5678"}, format="json"
    )
    assert r.status_code == 403

    # The chosen confirmer sees it and confirms with their OWN pin.
    cc = client_for(chosen)
    assert pr["id"] in [p["id"] for p in cc.get("/api/members/payment-requests/").json()]
    r = cc.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "1234"}, format="json"
    )
    assert r.status_code == 200, r.content


def test_session_confirm_requires_own_pin():
    alice, _ = make_member("sig1")
    conf, _ = make_member("sig_conf", ausschuss=True)
    set_pin(conf, "1234")
    ca, cc = client_for(alice), client_for(conf)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()

    # Without / with wrong pin -> refused.
    assert (
        cc.post(f"/api/members/payment-requests/{pr['id']}/confirm/").status_code == 400
    )
    r = cc.post(
        f"/api/members/payment-requests/{pr['id']}/confirm/", {"pin": "0000"}, format="json"
    )
    assert r.status_code == 400
    assert PaymentRequest.objects.get(pk=pr["id"]).state == PaymentRequestState.PENDING


def test_directed_request_rejects_unauthorised_confirmer():
    alice, _ = make_member("dir2")
    plain, _ = make_member("dir_plain")  # no Ausschuss
    ca = client_for(alice)
    add_stroke(ca)
    r = ca.post(
        "/api/members/me/pay/", {"confirmer_username": "dir_plain"}, format="json"
    )
    assert r.status_code == 400


def test_admin_timeline_groups_by_drink_and_excludes_undone():
    from django.contrib.auth import get_user_model

    user, profile = make_member("tlm1")
    admin = get_user_model().objects.create_user(
        username="tladmin", password="x", is_superuser=True
    )
    c = client_for(user)
    add_stroke(c, "tier_1")
    add_stroke(c, "tier_2")
    undone = add_stroke(c, "tier_2")
    c.post(f"/api/members/me/tally/{undone['id']}/undo/")

    ca = client_for(admin)
    data = ca.get(f"/api/members/{profile.id}/tally/timeline/?range=24h").json()
    assert data["bucket"] == "hour"
    assert set(data["drinks"]) == {"Strichliste 1 €", "Strichliste 2 €"}
    total = sum(p["total"] for p in data["points"])
    assert total == 2  # undone stroke + its reversal excluded


def test_timeline_is_admin_only():
    user, profile = make_member("tlm2")
    c = client_for(user)
    assert c.get(f"/api/members/{profile.id}/tally/timeline/").status_code == 403


def test_other_member_cannot_cancel_foreign_request():
    alice, _ = make_member("alice5")
    mallory, _ = make_member("mallory")
    ca, cm = client_for(alice), client_for(mallory)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()
    assert cm.post(f"/api/members/payment-requests/{pr['id']}/cancel/").status_code == 403


# --- inline confirmation: second person enters name + PIN on THIS device -------


def set_pin(user, pin: str):
    from django.contrib.auth.hashers import make_password

    profile = user.member_profile
    profile.pin = make_password(pin)
    profile.save(update_fields=["pin"])


def confirm_with_pin(client, pr_id, username, pin):
    return client.post(
        f"/api/members/payment-requests/{pr_id}/confirm-with-pin/",
        {"username": username, "pin": pin},
        format="json",
    )


def test_inline_pin_confirmation_by_ausschuss_settles():
    alice, profile = make_member("alice6")
    conf, _ = make_member("aus6", ausschuss=True)
    set_pin(conf, "1234")
    ca = client_for(alice)

    add_stroke(ca, "tier_2")
    pr = ca.post("/api/members/me/pay/").json()

    r = confirm_with_pin(ca, pr["id"], "aus6", "1234")
    assert r.status_code == 200, r.content
    assert open_balance(profile) == Decimal("0.00")
    payment = Payment.objects.get(payment_request_id=pr["id"])
    assert payment.confirmed_by.username == "aus6"
    assert payment.amount == Decimal("2.00")


def test_inline_pin_rejects_wrong_pin_and_audits():
    from apps.audit.models import AuditEvent

    alice, _ = make_member("alice7")
    conf, _ = make_member("aus7", ausschuss=True)
    set_pin(conf, "1234")
    ca = client_for(alice)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()

    r = confirm_with_pin(ca, pr["id"], "aus7", "9999")
    assert r.status_code == 400
    assert AuditEvent.objects.filter(
        action="member.payment_request.confirm.fail"
    ).exists()
    # Request stays open.
    assert PaymentRequest.objects.get(pk=pr["id"]).state == PaymentRequestState.PENDING


def test_inline_pin_blocks_self_confirmation():
    alice, _ = make_member("alice8", ausschuss=True)  # even authorised!
    set_pin(alice, "1234")
    ca = client_for(alice)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()
    assert confirm_with_pin(ca, pr["id"], "alice8", "1234").status_code == 403


def test_inline_pin_blocks_unauthorised_member():
    alice, _ = make_member("alice9")
    plain, _ = make_member("plain9")  # no Ausschuss role
    set_pin(plain, "1234")
    ca = client_for(alice)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()
    assert confirm_with_pin(ca, pr["id"], "plain9", "1234").status_code == 403


def test_inline_confirmation_with_admin_password_fallback():
    from django.contrib.auth import get_user_model

    alice, profile = make_member("alice10")
    admin = get_user_model().objects.create_user(
        username="admin10", password="adminpw", is_superuser=True
    )
    assert admin.is_superuser
    ca = client_for(alice)
    add_stroke(ca)
    pr = ca.post("/api/members/me/pay/").json()

    r = confirm_with_pin(ca, pr["id"], "admin10", "adminpw")
    assert r.status_code == 200, r.content
    assert open_balance(profile) == Decimal("0.00")
