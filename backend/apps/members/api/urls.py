from django.urls import path

from .timeline import MemberTallyTimelineView, MyTallyTimelineView
from .views import (
    AdminMemberListView,
    AdminMemberTallyCorrectView,
    AdminMemberTallyView,
    MyPayView,
    MyTallyUndoView,
    MyTallyView,
    PaymentRequestCancelView,
    PaymentRequestConfirmView,
    PaymentRequestConfirmWithPinView,
    PaymentRequestListView,
)

app_name = "members"

urlpatterns = [
    path("members/me/tally/", MyTallyView.as_view(), name="my-tally"),
    path(
        "members/me/tally/<uuid:pk>/undo/",
        MyTallyUndoView.as_view(),
        name="my-tally-undo",
    ),
    path("members/me/pay/", MyPayView.as_view(), name="my-pay"),
    path(
        "members/me/tally/timeline/",
        MyTallyTimelineView.as_view(),
        name="my-tally-timeline",
    ),
    path(
        "members/payment-requests/",
        PaymentRequestListView.as_view(),
        name="payment-requests",
    ),
    path(
        "members/payment-requests/<uuid:pk>/confirm/",
        PaymentRequestConfirmView.as_view(),
        name="payment-request-confirm",
    ),
    path(
        "members/payment-requests/<uuid:pk>/cancel/",
        PaymentRequestCancelView.as_view(),
        name="payment-request-cancel",
    ),
    path(
        "members/payment-requests/<uuid:pk>/confirm-with-pin/",
        PaymentRequestConfirmWithPinView.as_view(),
        name="payment-request-confirm-with-pin",
    ),
    path("members/", AdminMemberListView.as_view(), name="admin-members"),
    path(
        "members/<int:pk>/tally/",
        AdminMemberTallyView.as_view(),
        name="admin-member-tally",
    ),
    path(
        "members/<int:pk>/tally/correct/",
        AdminMemberTallyCorrectView.as_view(),
        name="admin-member-tally-correct",
    ),
    path(
        "members/<int:pk>/tally/timeline/",
        MemberTallyTimelineView.as_view(),
        name="admin-member-tally-timeline",
    ),
]
