from django.urls import path

from apps.marketing.presentation.views import MarketingStateView

urlpatterns = [
    path("state/", MarketingStateView.as_view(), name="customer-tracking-state"),
]
