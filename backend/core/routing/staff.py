from django.urls import include, path

urlpatterns = [
    path("", include("apps.staff.presentation.urls.staff")),
    path("support/", include("apps.support.presentation.urls.staff")),
    path("vote/", include("apps.vote.presentation.urls.staff")),
]
