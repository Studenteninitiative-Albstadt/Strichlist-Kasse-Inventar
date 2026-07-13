from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, DecimalField, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsMemberRole
from apps.audit.services import record
from apps.core.models import PriceTier
from apps.members.models import (
    MemberProfile,
    PaymentRequest,
    PaymentRequestState,
    TallyEntry,
)
from apps.payments.models import Payment, PaymentProvider, PaymentState

from .serializers import (
    AddStrokeSerializer,
    MemberBalanceSerializer,
    PaymentRequestSerializer,
    TallyCorrectSerializer,
    TallyEntrySerializer,
)

# Fixed member tally tiers (distinct from bar cash prices in catalog).
TIER_PRICES = {
    PriceTier.TIER_1.value: Decimal("1.00"),
    PriceTier.TIER_2.value: Decimal("2.00"),
}


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _open_entries(profile):
    return profile.entries.filter(settled_at__isnull=True)


class MyTallyView(APIView):
    """The logged-in member's own tally: summary + add a stroke."""

    permission_classes = [IsMemberRole]

    def _profile(self, request):
        return MemberProfile.objects.filter(user=request.user).first()

    def get(self, request):
        profile = self._profile(request)
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)
        # Open total + count include only unsettled entries; recent list shows all.
        open_qs = _open_entries(profile)
        entries = profile.entries.select_related("product", "reversed_by").all()[:50]
        total = open_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
        return Response(
            {
                "total": str(total),
                "count": open_qs.count(),
                "entries": TallyEntrySerializer(entries, many=True).data,
            }
        )

    @transaction.atomic
    def post(self, request):
        profile = self._profile(request)
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)

        ser = AddStrokeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        tier = ser.validated_data["price_tier"]
        qty = ser.validated_data["quantity"]
        amount = TIER_PRICES[tier] * qty

        entry = TallyEntry.objects.create(
            member=profile,
            price_tier=tier,
            quantity=qty,
            amount=amount,
            product_id=ser.validated_data.get("product_id"),
        )
        record(
            action="member.tally.add",
            actor=request.user,
            entity=entry,
            after={"tier": tier, "qty": qty, "amount": str(amount)},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(TallyEntrySerializer(entry).data, status=201)


UNDO_WINDOW_SECONDS = 15


class MyTallyUndoView(APIView):
    """Undo one of the member's own strokes within a short window (15 s)."""

    permission_classes = [IsMemberRole]

    @transaction.atomic
    def post(self, request, pk):
        profile = MemberProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)
        entry = get_object_or_404(
            TallyEntry.objects.select_for_update(), pk=pk, member=profile
        )
        if entry.settled_at is not None:
            return Response(
                {"detail": "Bereits beglichen — kein Storno möglich."}, status=400
            )
        if entry.reverses_id is not None or entry.amount < 0:
            return Response(
                {"detail": "Eine Storno-/Korrekturbuchung kann nicht storniert werden."},
                status=400,
            )
        if TallyEntry.objects.filter(reverses=entry).exists():
            return Response({"detail": "Bereits storniert."}, status=400)
        if timezone.now() - entry.created_at > timedelta(seconds=UNDO_WINDOW_SECONDS):
            return Response({"detail": "Storno-Fenster (15 s) abgelaufen."}, status=400)

        # Append-only: never delete — book a compensating entry instead.
        reversal = TallyEntry.objects.create(
            member=profile,
            price_tier=entry.price_tier,
            product_id=entry.product_id,
            quantity=entry.quantity,
            amount=-entry.amount,
            event_id=entry.event_id,
            reverses=entry,
        )
        record(
            action="member.tally.undo",
            actor=request.user,
            entity=reversal,
            before={"tier": entry.price_tier, "amount": str(entry.amount)},
            after={"reversal_id": str(reversal.id), "amount": str(reversal.amount)},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            {"undone": str(pk), "reversal": TallyEntrySerializer(reversal).data},
            status=200,
        )


class MyPayView(APIView):
    """Member requests settlement of their current open tally (four-eyes).

    GET returns the member's own currently-pending request (or null) so the UI
    survives a page reload; POST creates one. At most one PENDING request per
    member (checked here + DB unique constraint against races).
    """

    permission_classes = [IsMemberRole]

    def get(self, request):
        profile = MemberProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)
        pr = (
            PaymentRequest.objects.filter(
                member=profile, state=PaymentRequestState.PENDING
            )
            .order_by("-created_at")
            .first()
        )
        return Response(
            {"pending": PaymentRequestSerializer(pr).data if pr else None}
        )

    @transaction.atomic
    def post(self, request):
        profile = MemberProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Kein Mitgliedsprofil."}, status=400)

        if PaymentRequest.objects.filter(
            member=profile, state=PaymentRequestState.PENDING
        ).exists():
            return Response(
                {"detail": "Es gibt bereits eine offene Zahlungsanfrage."}, status=400
            )

        total = _open_entries(profile).aggregate(s=Sum("amount"))["s"] or Decimal(
            "0.00"
        )
        if total <= Decimal("0.00"):
            return Response(
                {"detail": "Kein offener Betrag zu begleichen."}, status=400
            )

        # Optional: direct the request at ONE named confirmer, who approves it
        # on their own device with their own PIN.
        confirmer = None
        confirmer_username = (request.data.get("confirmer_username") or "").strip()
        if confirmer_username:
            from django.contrib.auth import get_user_model

            confirmer = (
                get_user_model()
                .objects.filter(username=confirmer_username, is_active=True)
                .first()
            )
            if confirmer is None:
                return Response(
                    {"detail": f"Benutzer „{confirmer_username}“ nicht gefunden."},
                    status=400,
                )
            if confirmer == request.user:
                return Response(
                    {"detail": "Vier-Augen-Prinzip: du kannst dich nicht selbst wählen."},
                    status=400,
                )
            if not _may_confirm(confirmer):
                return Response(
                    {"detail": f"„{confirmer}“ ist nicht berechtigt, Zahlungen zu bestätigen."},
                    status=400,
                )

        try:
            with transaction.atomic():
                pr = PaymentRequest.objects.create(
                    member=profile,
                    amount=total,
                    state=PaymentRequestState.PENDING,
                    requested_by=request.user,
                    confirmer=confirmer,
                )
        except IntegrityError:
            return Response(
                {"detail": "Es gibt bereits eine offene Zahlungsanfrage."}, status=400
            )
        record(
            action="member.payment_request.create",
            actor=request.user,
            entity=pr,
            after={
                "amount": str(total),
                "state": pr.state,
                "confirmer": str(confirmer) if confirmer else None,
            },
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(PaymentRequestSerializer(pr).data, status=201)


class PaymentRequestListView(APIView):
    """The four-eyes queue as seen by the logged-in user.

    Directed requests appear only for their chosen confirmer; undirected ones
    for every authorised confirmer (Ausschuss / permission / superuser).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (
            PaymentRequest.objects.filter(state=PaymentRequestState.PENDING)
            .exclude(requested_by=request.user)
            .select_related("member", "member__user", "requested_by", "confirmer")
        )
        if _may_confirm(request.user):
            qs = qs.filter(Q(confirmer__isnull=True) | Q(confirmer=request.user))
        else:
            qs = qs.filter(confirmer=request.user)
        return Response(PaymentRequestSerializer(qs, many=True).data)


class PaymentRequestConfirmView(APIView):
    """Confirm a pending payment request under the four-eyes principle.

    The confirmer must differ from the requester and be authorised
    (Ausschuss role, the `members.can_confirm_payment` perm, or superuser).
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request, pk):
        # Row lock: two simultaneous confirmers can't both pass the PENDING check.
        pr = get_object_or_404(PaymentRequest.objects.select_for_update(), pk=pk)

        user = request.user
        if user == pr.requested_by or not _may_confirm(user):
            return Response(
                {"detail": "Vier-Augen-Prinzip: nicht berechtigt zu bestätigen."},
                status=403,
            )
        # Directed requests may only be confirmed by their chosen confirmer.
        if pr.confirmer_id and pr.confirmer_id != user.id:
            return Response(
                {"detail": "Diese Anfrage ist an eine andere Person gerichtet."},
                status=403,
            )

        # Signature step: confirming money requires re-entering the OWN PIN
        # (or password for accounts without one) — even in a logged-in session.
        confirmed, lock_msg = _verify_confirmer_credentials(
            user.username, request.data.get("pin") or ""
        )
        if confirmed is None:
            record(
                action="member.payment_request.confirm.fail",
                actor=user,
                entity=pr,
                after={"username": user.username, "reason": "own_pin"},
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response(
                {"detail": lock_msg or "PIN ungültig — Bestätigung abgebrochen."},
                status=400,
            )

        return _execute_confirmation(pr, user, request)


def _may_confirm(user) -> bool:
    """Four-eyes confirmers: Ausschuss role, explicit permission, or superuser."""
    return bool(
        user.is_superuser
        or user.has_role("Ausschuss")
        or user.has_perm("members.can_confirm_payment")
    )


def _execute_confirmation(pr: PaymentRequest, confirmer, request) -> Response:
    """Shared confirm core (caller holds the row lock and did the auth checks)."""
    user = confirmer

    if pr.state != PaymentRequestState.PENDING:
        return Response(
            {"detail": f"Anfrage ist nicht offen (Status: {pr.state})."},
            status=400,
        )

    before = {"state": pr.state, "amount": str(pr.amount)}
    now = timezone.now()

    # Settle exactly the entries the request was based on: open entries that
    # existed when the request was created. Strokes added afterwards stay
    # open for the next request. A reversal always travels with its original
    # (even if booked after the request), so the pair nets out. The amount
    # is recomputed from that set so payment == cleared debt even if an
    # undo happened in between.
    eligible = TallyEntry.objects.filter(
        Q(created_at__lte=pr.created_at)
        | Q(reverses__created_at__lte=pr.created_at),
        member=pr.member,
        settled_at__isnull=True,
    )
    actual = eligible.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")

    if actual <= Decimal("0.00"):
        # Fully undone/corrected in the meantime — nothing to settle.
        pr.state = PaymentRequestState.CANCELLED
        pr.save(update_fields=["state", "updated_at"])
        record(
            action="member.payment_request.cancel",
            actor=user,
            entity=pr,
            before=before,
            after={"state": pr.state, "reason": "Offener Betrag ist 0."},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            {"id": str(pr.id), "state": pr.state, "entries_settled": 0}
        )

    pr.state = PaymentRequestState.CONFIRMED
    pr.confirmed_by = user
    pr.confirmed_at = now
    pr.amount = actual  # keep request, payment and settled entries consistent
    pr.save(
        update_fields=["state", "confirmed_by", "confirmed_at", "amount", "updated_at"]
    )

    payment = Payment.objects.create(
        amount=actual,
        currency="EUR",
        provider=PaymentProvider.MEMBER_TALLY,
        state=PaymentState.CAPTURED,
        initiated_by=pr.requested_by,
        confirmed_by=user,
        payment_request=pr,
    )

    settled = eligible.update(settled_at=now, settlement=pr)

    record(
        action="member.payment_request.confirm",
        actor=user,
        entity=pr,
        before=before,
        after={
            "member": str(pr.member.user),
            "state": pr.state,
            "amount": str(actual),
            "payment_id": str(payment.id),
            "entries_settled": settled,
        },
        ip_address=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )
    record(
        action="payment.capture",
        actor=user,
        entity=payment,
        after={
            "member": str(pr.member.user),
            "requested_by": str(pr.requested_by),
            "provider": payment.provider,
            "state": payment.state,
            "amount": str(payment.amount),
        },
        ip_address=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )

    return Response(
        {
            "id": str(pr.id),
            "state": pr.state,
            "payment_id": str(payment.id),
            "entries_settled": settled,
        }
    )


class PaymentRequestConfirmWithPinView(APIView):
    """Four-eyes confirmation directly on the requester's device.

    The confirmer does not need an own session: they enter their username +
    PIN (or password for accounts without a PIN) right in the requester's UI —
    like a supervisor override at a till. Same rules as the session-based
    confirm: confirmer ≠ requester and must be authorised (Ausschuss /
    `can_confirm_payment` / superuser). PIN attempts are throttled and failed
    attempts are audited.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request, pk):
        pr = get_object_or_404(PaymentRequest.objects.select_for_update(), pk=pk)

        username = (request.data.get("username") or "").strip()
        secret = request.data.get("pin") or ""

        confirmer, lock_msg = _verify_confirmer_credentials(username, secret)
        if confirmer is None:
            record(
                action="member.payment_request.confirm.fail",
                actor=request.user,
                entity=pr,
                after={
                    "username": username[:150],
                    "reason": "locked" if lock_msg else "credentials",
                },
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response(
                {"detail": lock_msg or "Name oder PIN ungültig."}, status=400
            )

        if pr.confirmer_id and pr.confirmer_id != confirmer.id:
            return Response(
                {"detail": "Diese Anfrage ist an eine andere Person gerichtet."},
                status=403,
            )

        if confirmer == pr.requested_by:
            return Response(
                {"detail": "Vier-Augen-Prinzip: eigene Anfrage kann nicht selbst bestätigt werden."},
                status=403,
            )
        if not _may_confirm(confirmer):
            return Response(
                {"detail": f"„{confirmer}“ ist nicht berechtigt, Zahlungen zu bestätigen."},
                status=403,
            )

        return _execute_confirmation(pr, confirmer, request)


def _verify_confirmer_credentials(username: str, secret: str):
    """Resolve username + PIN (fallback: password) to an active user.

    Returns (user, lock_message): user is None on failure; lock_message is a
    user-facing lockout notice when one applies. Wrong attempts escalate the
    lockout counters (see apps.accounts.lockout).
    """
    from django.contrib.auth import get_user_model

    from apps.accounts import lockout

    if not username or not secret:
        return None, None
    try:
        user = (
            get_user_model()
            .objects.select_related("member_profile")
            .get(username=username)
        )
    except get_user_model().DoesNotExist:
        return None, None
    if not user.is_active:
        return None, None

    profile = getattr(user, "member_profile", None)
    if profile is not None and profile.pin:
        try:
            if lockout.check_pin(profile, secret):
                return user, None
        except lockout.LockoutError as exc:
            return None, str(exc)
        return None, None

    # Accounts without a PIN (e.g. admins) confirm with their password.
    wait = lockout.password_locked(user)
    if wait is not None:
        return None, f"Konto vorübergehend gesperrt — bitte {wait} s warten."
    if user.has_usable_password() and user.check_password(secret):
        lockout.register_password_success(user)
        return user, None
    if user.has_usable_password():
        lockout.register_password_failure(user)
    return None, None


class PaymentRequestCancelView(APIView):
    """Cancel a pending request — by its requester, an admin, or Ausschuss."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        pr = get_object_or_404(PaymentRequest.objects.select_for_update(), pk=pk)
        user = request.user
        allowed = (
            user == pr.requested_by
            or user.is_superuser
            or user.has_role("Admin")
            or user.has_role("Ausschuss")
        )
        if not allowed:
            return Response({"detail": "Nicht berechtigt."}, status=403)
        if pr.state != PaymentRequestState.PENDING:
            return Response(
                {"detail": f"Anfrage ist nicht offen (Status: {pr.state})."}, status=400
            )
        before = {"state": pr.state}
        pr.state = PaymentRequestState.CANCELLED
        pr.save(update_fields=["state", "updated_at"])
        record(
            action="member.payment_request.cancel",
            actor=user,
            entity=pr,
            before=before,
            after={"state": pr.state},
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"id": str(pr.id), "state": pr.state})


class AdminMemberListView(APIView):
    """Admin overview: all members with their current open balance."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        dec = DecimalField(max_digits=12, decimal_places=2)
        qs = (
            MemberProfile.objects.select_related("user")
            .annotate(
                open_balance=Coalesce(
                    Sum("entries__amount", filter=Q(entries__settled_at__isnull=True)),
                    Decimal("0.00"),
                    output_field=dec,
                ),
                open_count=Count(
                    "entries", filter=Q(entries__settled_at__isnull=True)
                ),
            )
            .order_by("user__display_name", "user__username")
        )
        return Response(MemberBalanceSerializer(qs, many=True).data)


class AdminMemberTallyView(APIView):
    """Admin view of one member's tally entries."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        profile = get_object_or_404(MemberProfile, pk=pk)
        entries = profile.entries.all()
        open_total = _open_entries(profile).aggregate(s=Sum("amount"))[
            "s"
        ] or Decimal("0.00")
        return Response(
            {
                "member": str(profile.user),
                "open_balance": str(open_total),
                "open_count": _open_entries(profile).count(),
                "entries": TallyEntrySerializer(entries, many=True).data,
            }
        )


class AdminMemberTallyCorrectView(APIView):
    """Admin correction of a member's tally — append-only and auditable.

    Two modes (see TallyCorrectSerializer):
      - "adjust": appends a new signed adjusting TallyEntry. Existing strokes are
        never edited or deleted, preserving an append-only ledger.
      - "settle": stamps the member's currently-open entries as settled (no Payment
        created) — for manual/offline settlement.
    """

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        profile = get_object_or_404(MemberProfile, pk=pk)
        ser = TallyCorrectSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        reason = data.get("reason", "")

        if data["mode"] == "adjust":
            amount = data["amount"]
            entry = TallyEntry.objects.create(
                member=profile,
                price_tier=PriceTier.TIER_1.value,
                quantity=1,
                amount=amount,
            )
            record(
                action="member.tally.correct.adjust",
                actor=request.user,
                entity=entry,
                after={
                    "member": str(profile.user),
                    "amount": str(amount),
                    "reason": reason,
                },
                ip_address=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            return Response(
                {"mode": "adjust", "entry": TallyEntrySerializer(entry).data},
                status=201,
            )

        # mode == "settle"
        now = timezone.now()
        settled = TallyEntry.objects.filter(
            member=profile, settled_at__isnull=True
        ).update(settled_at=now)
        record(
            action="member.tally.correct.settle",
            actor=request.user,
            entity=profile,
            after={
                "member": str(profile.user),
                "entries_settled": settled,
                "reason": reason,
            },
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"mode": "settle", "entries_settled": settled})
