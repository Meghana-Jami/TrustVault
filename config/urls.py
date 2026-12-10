
from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("documents/", include("documents.urls")),
    path(
        "",
        RedirectView.as_view(
            pattern_name="documents:dashboard",
            permanent=False,
        ),
        name="home",
    ),
]
