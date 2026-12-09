
import mimetypes

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth.forms import AuthenticationForm

from .audit import create_audit_log
from .models import Document, DocumentShare
from .permissions import can_view_document, can_download_document
from .forms import SignUpForm, DocumentUploadForm
from .services import upload_document


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("documents:dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Account created successfully. Please log in."
            )
            return redirect("documents:login")
    else:
        form = SignUpForm()

    return render(
        request,
        "registration/signup.html",
        {"form": form},
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("documents:dashboard")

    if request.method == "POST":
        form = AuthenticationForm(
            request,
            data=request.POST,
        )

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            create_audit_log(
                actor=user,
                action="login",
                details={"username": user.username},
            )

            return redirect("documents:dashboard")
    else:
        form = AuthenticationForm()

    return render(
        request,
        "registration/login.html",
        {"form": form},
    )


@login_required
def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "You have logged out successfully.")
        return redirect("documents:login")

    return redirect("documents:dashboard")


@login_required
def view_document(request, document_id):
    document = get_object_or_404(Document, pk=document_id)

    if not can_view_document(request.user, document):
        raise PermissionDenied(
            "You do not have permission to view this document."
        )

    content_type, _ = mimetypes.guess_type(
        document.original_filename
    )

    allowed_types = {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
    }

    if content_type not in allowed_types:
        raise PermissionDenied(
            "This file type cannot be previewed."
        )

    if not document.file or not document.file.storage.exists(
        document.file.name
    ):
        raise Http404("Document file not found.")

    create_audit_log(
        actor=request.user,
        action="view",
        document=document,
        details={"filename": document.original_filename},
    )

    response = FileResponse(
        document.file.open("rb"),
        content_type=content_type,
        as_attachment=False,
        filename=document.original_filename,
    )

    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"

    return response


@login_required
def download_document(request, document_id):
    document = get_object_or_404(Document, pk=document_id)

    if not can_download_document(request.user, document):
        raise PermissionDenied(
            "You do not have permission to download this document."
        )

    if not document.file or not document.file.storage.exists(
        document.file.name
    ):
        raise Http404("Document file not found.")

    create_audit_log(
        actor=request.user,
        action="download",
        document=document,
        details={"filename": document.original_filename},
    )

    response = FileResponse(
        document.file.open("rb"),
        content_type="application/octet-stream",
        as_attachment=True,
        filename=document.original_filename,
    )

    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"

    return response

@login_required
def dashboard_view(request):
    owned_documents = Document.objects.filter(
        owner=request.user
    ).order_by("-uploaded_at")

    shared_documents = Document.objects.filter(
        shares__shared_with=request.user,
        shares__revoked_at__isnull=True,
    ).distinct().order_by("-uploaded_at")

    return render(
        request,
        "documents/dashboard.html",
        {
            "owned_documents": owned_documents,
            "shared_documents": shared_documents,
        },
    )

@login_required
def upload_document_view(request):
    if request.method == "POST":
        form = DocumentUploadForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            upload_document(
                owner=request.user,
                uploaded_file=form.cleaned_data["file"],
                title=form.cleaned_data["title"],
            )

            messages.success(
                request,
                "Document uploaded successfully!",
            )

            return redirect("documents:dashboard")
    else:
        form = DocumentUploadForm()

    return render(
        request,
        "documents/upload.html",
        {"form": form},
    )