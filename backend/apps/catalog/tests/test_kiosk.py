"""Kiosk drinks-menu tests: token gate, event grouping, sold-out marker."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import DrinkCategory, KioskToken, Price, Product
from apps.events.models import Event, EventDrinkGroup, EventState
from apps.inventory.models import MovementReason, StockItem, StockMovement

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalog():
    cat = DrinkCategory.objects.create(name="Bier", slug="bier", sort_order=1)
    beer = Product.objects.create(name="Hirsch Helles", category=cat)
    Price.objects.create(product=beer, amount=Decimal("2.50"), valid_from=timezone.now())
    cola = Product.objects.create(name="Fritz Kola", category=cat, is_special=True)
    Price.objects.create(product=cola, amount=Decimal("2.00"), valid_from=timezone.now())
    return {"category": cat, "beer": beer, "cola": cola}


def menu(client: APIClient, key: str):
    return client.get("/api/catalog/kiosk/menu/", {"key": key})


def test_menu_requires_valid_token(catalog):
    c = APIClient()
    assert menu(c, "").status_code == 403
    assert menu(c, "wrong-key").status_code == 403

    token = KioskToken.objects.create(label="TV Bar")
    r = menu(c, token.token)
    assert r.status_code == 200

    token.is_active = False
    token.save(update_fields=["is_active"])
    assert menu(c, token.token).status_code == 403


def test_menu_shows_catalog_with_prices_and_specials(catalog):
    token = KioskToken.objects.create()
    r = menu(APIClient(), token.token)
    data = r.json()
    assert data["event"] is None
    assert len(data["sections"]) == 1
    products = {p["name"]: p for p in data["sections"][0]["products"]}
    assert products["Hirsch Helles"]["price"] == "2.50"
    assert products["Fritz Kola"]["is_special"] is True
    assert products["Hirsch Helles"]["sold_out"] is False


def test_sold_out_marker_follows_stock_ledger(catalog):
    item = StockItem.objects.create(product=catalog["beer"], name="Hirsch Helles")
    StockMovement.objects.create(
        item=item,
        delta_qty=Decimal("-3"),
        reason=MovementReason.SALE,
        occurred_at=timezone.now(),
    )
    token = KioskToken.objects.create()
    data = menu(APIClient(), token.token).json()
    products = {p["name"]: p for p in data["sections"][0]["products"]}
    assert products["Hirsch Helles"]["sold_out"] is True
    assert products["Fritz Kola"]["sold_out"] is False  # no stock tracking -> never out


def test_active_event_with_groups_takes_over(catalog):
    event = Event.objects.create(
        name="Sommerfest", date=timezone.now().date(), state=EventState.ACTIVE
    )
    group = EventDrinkGroup.objects.create(event=event, name="Abendkarte")
    group.products.add(catalog["cola"])

    token = KioskToken.objects.create()
    data = menu(APIClient(), token.token).json()
    assert data["event"]["name"] == "Sommerfest"
    assert [s["name"] for s in data["sections"]] == ["Abendkarte"]
    names = [p["name"] for p in data["sections"][0]["products"]]
    assert names == ["Fritz Kola"]


def test_token_management_is_admin_only(catalog):
    User = get_user_model()
    member = User.objects.create_user(username="m", password="x")
    member.groups.add(Group.objects.get(name="Mitglied"))
    admin = User.objects.create_user(username="a", password="x")
    admin.groups.add(Group.objects.get(name="Admin"))

    cm, ca = APIClient(), APIClient()
    cm.force_login(member)
    ca.force_login(admin)

    assert cm.get("/api/catalog/admin/kiosk-tokens/").status_code == 403
    r = ca.post("/api/catalog/admin/kiosk-tokens/", {"label": "TV"}, format="json")
    assert r.status_code == 201
    token_id = r.json()["id"]
    assert ca.delete(f"/api/catalog/admin/kiosk-tokens/{token_id}/").status_code == 204
    assert KioskToken.objects.count() == 0
