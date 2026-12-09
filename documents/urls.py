
from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    # Dashboard
    path("", views.dashboard_view, name="dashboard"),

    # Authentication
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Document upload
    path("upload/", views.upload_document_view, name="upload"),

    # Document access
    path(
        "<int:document_id>/view/",
        views.view_document,
        name="view_document",
    ),
    path(
        "<int:document_id>/download/",
        views.download_document,
        name="download_document",
    ),
]
