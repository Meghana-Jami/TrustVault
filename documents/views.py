import mimetypes

import pymupdf

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST

from .audit import create_audit_log
from .forms import SignUpForm, DocumentUploadForm, DocumentShareForm
from .models import Document, DocumentShare
from .permissions import (
    can_view_document,
    can_download_document,
    can_manage_sharing,
)
from .services import (
    upload_document,
    share_document as share_document_service,
    revoke_document_share,
    delete_document,
)


# Bound preview rendering to reduce the risk of excessive server-side work.
MAX_PREVIEW_PAGES = 200
PREVIEW_SCALE = 1.5


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("documents:dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Account created successfully. Please log in.")
            return redirect("documents:login")
    else:
        form = SignUpForm()

    return render(request, "registration/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("documents:dashboard")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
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

    return render(request, "registration/login.html", {"form": form})


@login_required
def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "You have logged out successfully.")
        return redirect("documents:login")
    return redirect("documents:dashboard")


@login_required
def dashboard_view(request):
    active_shares = DocumentShare.objects.filter(
        revoked_at__isnull=True
    ).select_related("shared_with")

    owned_documents = (
        Document.objects.filter(owner=request.user)
        .prefetch_related(
            Prefetch("shares", queryset=active_shares, to_attr="active_shares")
        )
        .order_by("-uploaded_at")
    )

    shared_documents = (
        Document.objects.filter(
            shares__shared_with=request.user,
            shares__revoked_at__isnull=True,
        )
        .distinct()
        .prefetch_related(
            Prefetch(
                "shares",
                queryset=DocumentShare.objects.filter(
                    shared_with=request.user,
                    revoked_at__isnull=True,
                ),
                to_attr="current_user_shares",
            )
        )
        .order_by("-uploaded_at")
    )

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
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            upload_document(
                owner=request.user,
                uploaded_file=form.cleaned_data["file"],
                title=form.cleaned_data["title"],
            )
            messages.success(request, "Document uploaded successfully!")
            return redirect("documents:dashboard")
    else:
        form = DocumentUploadForm()

    return render(request, "documents/upload.html", {"form": form})


@login_required
def share_document_view(request, document_id):
    document = get_object_or_404(Document, pk=document_id)
    if not can_manage_sharing(request.user, document):
        raise PermissionDenied("Only the document owner can share this document.")

    if request.method == "POST":
        form = DocumentShareForm(request.POST)
        if form.is_valid():
            share_document_service(
                owner=request.user,
                document=document,
                target_user=form.target_user,
                permission=form.cleaned_data["permission"],
            )
            messages.success(request, f"Document shared with {form.target_user.username}.")
            return redirect("documents:dashboard")
    else:
        form = DocumentShareForm()

    return render(
        request,
        "documents/share_document.html",
        {"form": form, "document": document},
    )


@login_required
@require_POST
def revoke_document_share_view(request, document_id, user_id):
    document = get_object_or_404(Document, pk=document_id)
    if not can_manage_sharing(request.user, document):
        raise PermissionDenied("Only the document owner can revoke access.")

    target_user = get_object_or_404(User, pk=user_id)
    active_share_exists = DocumentShare.objects.filter(
        document=document,
        shared_with=target_user,
        revoked_at__isnull=True,
    ).exists()

    if not active_share_exists:
        messages.error(request, "No active share exists for this user.")
        return redirect("documents:dashboard")

    revoke_document_share(
        owner=request.user,
        document=document,
        target_user=target_user,
    )
    messages.success(request, f"Access revoked for {target_user.username}.")
    return redirect("documents:dashboard")


@login_required
@require_POST
def delete_document_view(request, document_id):
    document = get_object_or_404(Document, pk=document_id)
    if not can_manage_sharing(request.user, document):
        raise PermissionDenied("Only the document owner can delete this document.")

    document_title = document.title
    delete_document(owner=request.user, document=document)
    messages.success(request, f"Document '{document_title}' deleted successfully.")
    return redirect("documents:dashboard")


@login_required
def view_document(request, document_id):
    """Show PDFs as server-rendered page images, not as the original PDF."""
    document = get_object_or_404(Document, pk=document_id)
    if not can_view_document(request.user, document):
        raise PermissionDenied("You do not have permission to view this document.")

    if not document.file or not document.file.storage.exists(document.file.name):
        raise Http404("Document file not found.")

    content_type, _ = mimetypes.guess_type(document.original_filename)
    allowed_types = {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
    }
    if content_type not in allowed_types:
        raise PermissionDenied("This file type cannot be previewed.")

    create_audit_log(
        actor=request.user,
        action="view",
        document=document,
        details={"filename": document.original_filename},
    )

    if content_type == "application/pdf":
        try:
            with document.file.open("rb") as source_file:
                pdf_bytes = source_file.read()
            with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
                page_count = pdf.page_count
        except Exception as exc:
            raise Http404("The PDF could not be opened for preview.") from exc

        if page_count < 1:
            raise Http404("The PDF contains no pages.")
        if page_count > MAX_PREVIEW_PAGES:
            return HttpResponse(
                f"This PDF has {page_count} pages. Preview is limited to {MAX_PREVIEW_PAGES} pages.",
                status=413,
            )

        response = render(
            request,
            "documents/pdf_viewer.html",
            {
                "document": document,
                "page_numbers": range(1, page_count + 1),
            },
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "same-origin"
        return response

    # Images are still delivered inline. Browsers may allow users to save them;
    # this viewer is not DRM and cannot prevent screenshots or copying.
    response = FileResponse(
        document.file.open("rb"),
        content_type=content_type,
        as_attachment=False,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    return response


@login_required
def preview_document_page(request, document_id, page_number):
    """Render one PDF page to PNG after checking current access on every request."""
    document = get_object_or_404(Document, pk=document_id)
    if not can_view_document(request.user, document):
        raise PermissionDenied("You do not have permission to view this document.")

    if not document.file or not document.file.storage.exists(document.file.name):
        raise Http404("Document file not found.")

    content_type, _ = mimetypes.guess_type(document.original_filename)
    if content_type != "application/pdf":
        raise Http404("Page previews are available only for PDF documents.")

    try:
        with document.file.open("rb") as source_file:
            pdf_bytes = source_file.read()
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
            if page_number < 1 or page_number > pdf.page_count:
                raise Http404("PDF page not found.")
            if pdf.page_count > MAX_PREVIEW_PAGES:
                return HttpResponse("PDF preview page limit exceeded.", status=413)
            page = pdf.load_page(page_number - 1)
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(PREVIEW_SCALE, PREVIEW_SCALE),
                alpha=False,
            )
            png_bytes = pixmap.tobytes("png")
    except Http404:
        raise
    except Exception as exc:
        raise Http404("The PDF page could not be rendered.") from exc

    response = HttpResponse(png_bytes, content_type="image/png")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


@login_required
def download_document(request, document_id):
    document = get_object_or_404(Document, pk=document_id)
    if not can_download_document(request.user, document):
        raise PermissionDenied("You do not have permission to download this document.")

    if not document.file or not document.file.storage.exists(document.file.name):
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
