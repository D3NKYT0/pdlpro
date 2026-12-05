from django.urls import path

from apps.vote.presentation.views.staff import (
    StaffTopsiteDetailView,
    StaffTopsiteDiagnoseView,
    StaffTopsiteListView,
    StaffVoteClaimsView,
    StaffVoteConfigView,
)

urlpatterns = [
    path("", StaffVoteConfigView.as_view(), name="staff-vote-config"),
    path("claims/", StaffVoteClaimsView.as_view(), name="staff-vote-claims"),
    path("topsites/", StaffTopsiteListView.as_view(), name="staff-vote-topsites"),
    path("topsites/<uuid:topsite_id>/", StaffTopsiteDetailView.as_view(), name="staff-vote-topsite"),
    path("topsites/<uuid:topsite_id>/test/", StaffTopsiteDiagnoseView.as_view(), name="staff-vote-topsite-test"),
]
