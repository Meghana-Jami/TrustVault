
from django.urls import path
from . import views

app_name = "documents"

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("upload/", views.upload_document_view, name="upload"),

    path(
        "<int:document_id>/share/",
        views.share_document_view,
        name="share_document",
    ),
    path(
        "<int:document_id>/revoke/<int:user_id>/",
        views.revoke_document_share_view,
        name="revoke_share",
    ),
    path(
        "<int:document_id>/delete/",
        views.delete_document_view,
        name="delete_document",
    ),
    path(
        "<int:document_id>/preview/<int:page_number>/",
        views.preview_document_page,
        name="preview_page",
    ),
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
