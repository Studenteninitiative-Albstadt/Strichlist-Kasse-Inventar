"""Seed demo data: test users (with role groups) + a drink catalog.

Idempotent — safe to run repeatedly:

    docker compose exec backend python manage.py seed_demo
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import UserKind
from apps.catalog.models import DrinkCategory, Price, Product, ProductRole
from apps.inventory.models import MovementReason, StockItem, StockMovement
from apps.members.models import MemberProfile

User = get_user_model()

# username, display, kind, password, pin, groups, is_superuser
USERS = [
    ("admin", "Admin", UserKind.ADMIN, "admin-dev-2026", None, ["Admin"], True),
    ("ausschuss1", "Anna Ausschuss", UserKind.MEMBER, "pass1234", "1111", ["Mitglied", "Ausschuss"], False),
    ("member1", "Max Mitglied", UserKind.MEMBER, "pass1234", "2222", ["Mitglied"], False),
    ("bar1", "Bea Bar", UserKind.BAR_STAFF, "pass1234", None, ["Bar"], False),
]

# slug, name, sort_order
CATEGORIES = [
    ("flaschenbier", "Flaschenbier", 1),
    ("softdrinks", "Softdrinks", 2),
    ("longdrinks", "Longdrinks", 3),
    ("shots", "Shots", 4),
    ("specials", "Specials", 5),
]

# category_slug, name, role, price, is_special
PRODUCTS = [
    ("flaschenbier", "Helles 0,5l", ProductRole.STANDARD, "2.00", False),
    ("flaschenbier", "Pils 0,5l", ProductRole.STANDARD, "2.00", False),
    ("flaschenbier", "Weizen 0,5l", ProductRole.STANDARD, "2.50", False),
    ("flaschenbier", "Radler 0,5l", ProductRole.STANDARD, "2.00", False),
    ("softdrinks", "Cola 0,33l", ProductRole.MIXER, "1.50", False),
    ("softdrinks", "Fanta 0,33l", ProductRole.MIXER, "1.50", False),
    ("softdrinks", "Sprite 0,33l", ProductRole.MIXER, "1.50", False),
    ("softdrinks", "Apfelschorle 0,33l", ProductRole.MIXER, "1.50", False),
    ("softdrinks", "Wasser 0,5l", ProductRole.STANDARD, "1.00", False),
    ("longdrinks", "Vodka", ProductRole.SPIRIT, "4.00", False),
    ("longdrinks", "Gin", ProductRole.SPIRIT, "4.50", False),
    ("longdrinks", "Whiskey", ProductRole.SPIRIT, "5.00", False),
    ("longdrinks", "Rum", ProductRole.SPIRIT, "4.00", False),
    ("shots", "Jägermeister", ProductRole.STANDARD, "2.00", False),
    ("shots", "Tequila", ProductRole.STANDARD, "2.00", False),
    ("shots", "Sambuca", ProductRole.STANDARD, "2.00", False),
    ("specials", "Aperol Spritz", ProductRole.STANDARD, "5.00", True),
    ("specials", "Hugo", ProductRole.STANDARD, "5.00", True),
]


class Command(BaseCommand):
    help = "Seed demo data: test users (with roles) + drink catalog."

    def handle(self, *args, **options):
        self._seed_users()
        self._seed_catalog()
        self.stdout.write(self.style.SUCCESS("Seed abgeschlossen."))

    def _seed_users(self):
        for username, display, kind, password, pin, groups, is_su in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"display_name": display, "kind": kind},
            )
            user.display_name = display
            user.kind = kind
            user.is_superuser = is_su
            user.is_staff = is_su
            user.set_password(password)
            user.save()
            user.groups.set(Group.objects.filter(name__in=groups))
            if pin is not None:
                MemberProfile.objects.update_or_create(
                    user=user, defaults={"pin": make_password(pin)}
                )
            self.stdout.write(
                f"  user {username} ({'neu' if created else 'akt.'}) "
                f"groups={groups} pin={'ja' if pin else 'nein'}"
            )

    def _seed_catalog(self):
        cats = {}
        for slug, name, sort in CATEGORIES:
            cat, _ = DrinkCategory.objects.get_or_create(
                slug=slug, defaults={"name": name, "sort_order": sort}
            )
            cats[slug] = cat

        now = timezone.now()
        for slug, name, role, price, is_special in PRODUCTS:
            product, _ = Product.objects.get_or_create(
                name=name,
                category=cats[slug],
                defaults={"role": role, "is_special": is_special},
            )
            product.role = role
            product.is_special = is_special
            product.is_active = True
            product.save()

            if product.current_price is None:
                Price.objects.create(
                    product=product, amount=Decimal(price), valid_from=now
                )

            item, created = StockItem.objects.get_or_create(
                product=product, defaults={"name": name, "unit": "Stück"}
            )
            if created:
                StockMovement.objects.create(
                    item=item,
                    delta_qty=Decimal("100"),
                    reason=MovementReason.PURCHASE,
                    occurred_at=now,
                    note="Seed-Anfangsbestand",
                )

        self.stdout.write(
            f"  catalog: {len(cats)} Kategorien, {len(PRODUCTS)} Produkte"
        )
