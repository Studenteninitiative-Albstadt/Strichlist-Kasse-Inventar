"""Seed the role groups after migrations.

Roles/permissions live in **Django Groups** — a user may hold several
(Mitglied + Bar + Ausschuss + …). The `User.kind` field is only the *primary
login flow*, not the permission source.

The seeding runs on `post_migrate` of the LAST local app so that auto-generated
permissions from earlier apps (e.g. ``members.can_confirm_payment``) already exist
by the time we assign them.
"""

from django.db.models.signals import post_migrate
from django.dispatch import receiver

ROLE_BAR = "Bar"
ROLE_MEMBER = "Mitglied"
ROLE_AUSSCHUSS = "Ausschuss"
ROLE_ADMIN = "Admin"
ROLE_GROUPS = (ROLE_BAR, ROLE_MEMBER, ROLE_AUSSCHUSS, ROLE_ADMIN)

# post_migrate of this (last) local app triggers seeding -> all perms exist.
_SEED_TRIGGER_APP = "analytics"


@receiver(post_migrate)
def seed_role_groups(sender, **kwargs):
    if sender is None or getattr(sender, "label", None) != _SEED_TRIGGER_APP:
        return

    from django.contrib.auth.models import Group, Permission

    groups = {
        name: Group.objects.get_or_create(name=name)[0] for name in ROLE_GROUPS
    }

    # Four-eyes confirmation permission -> Ausschuss + Admin (idempotent).
    perm = Permission.objects.filter(codename="can_confirm_payment").first()
    if perm:
        groups[ROLE_AUSSCHUSS].permissions.add(perm)
        groups[ROLE_ADMIN].permissions.add(perm)
