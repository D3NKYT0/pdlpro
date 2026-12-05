from django.urls import path

from apps.vote.presentation.views.customer import VoteClaimView, VotePanelView

urlpatterns = [
    path("", VotePanelView.as_view(), name="customer-vote-panel"),
    path("<uuid:topsite_id>/claim/", VoteClaimView.as_view(), name="customer-vote-claim"),
]
