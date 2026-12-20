from django.urls import path

from apps.marketing.presentation.views import TrackMetaEventView

urlpatterns = [
    path("meta/events/", TrackMetaEventView.as_view(), name="public-tracking-meta-event"),
]
