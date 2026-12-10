
import logging

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .audit import create_audit_log
from .models import Document, DocumentShare
from .permissions import can_manage_sharing
from .validators import validate_document_file


logger = logging.getLogger(__name__)


@transaction.atomic
def share_document(owner, document, target_user, permission):
    if not can_manage_sharing(owner, document):
        raise PermissionDenied(
            "Only the document owner can share it."
        )

    if target_user.pk == owner.pk:
        raise ValidationError(
            "You cannot share a document with yourself."
        )

    if permission not in DocumentShare.Permission.values:
        raise ValidationError("Invalid sharing permission.")

    active_share = DocumentShare.objects.filter(
        document=document,
        shared_with=target_user,
        revoked_at__isnull=True,
    ).first()

    if active_share:
        active_share.permission = permission
        active_share.save(update_fields=["permission"])
    else:
        active_share = DocumentShare.objects.create(
            document=document,
            shared_with=target_user,
            permission=permission,
        )

    create_audit_log(
        actor=owner,
        action="share",
        document=document,
        details={
            "shared_with_user_id": target_user.pk,
            "permission": permission,
        },
    )

    return active_share


@transaction.atomic
def revoke_document_share(owner, document, target_user):
    if not can_manage_sharing(owner, document):
        raise PermissionDenied(
            "Only the document owner can revoke sharing."
        )

    share = DocumentShare.objects.filter(
        document=document,
        shared_with=target_user,
        revoked_at__isnull=True,
    ).first()

    if not share:
        raise ValidationError(
            "No active share exists for this user."
        )

    share.revoked_at = timezone.now()
    share.save(update_fields=["revoked_at"])

    create_audit_log(
        actor=owner,
        action="revoke",
        document=document,
        details={
            "shared_with_user_id": target_user.pk,
        },
    )

    return share


@transaction.atomic
def upload_document(owner, uploaded_file, title):
    if not owner.is_authenticated:
        raise PermissionDenied("Login required.")

    if not title or not title.strip():
        raise ValidationError("Document title is required.")

    validate_document_file(uploaded_file)

    document = Document(
        owner=owner,
        title=title.strip(),
        original_filename=uploaded_file.name,
    )

    try:
        document.file = uploaded_file
        document.save()

        create_audit_log(
            actor=owner,
            action="upload",
            document=document,
            details={
                "filename": uploaded_file.name,
            },
        )

    except Exception:
        if document.file and document.file.name:
            try:
                document.file.storage.delete(document.file.name)
            except Exception:
                logger.exception(
                    "Failed to clean up uploaded file: %s",
                    document.file.name,
                )

        raise

    return document


def delete_document(owner, document):
    """
    Permanently delete a document.

    Only the owner can delete it.
    The audit entry is preserved.
    The physical file is deleted after the database transaction commits.
    """

    if not can_manage_sharing(owner, document):
        raise PermissionDenied(
            "Only the document owner can delete this document."
        )

    document_id = document.pk
    document_title = document.title
    filename = document.original_filename
    file_field = document.file
    storage = file_field.storage
    file_name = file_field.name

    with transaction.atomic():
        # Preserve deletion history before deleting the document.
        create_audit_log(
            actor=owner,
            action="delete",
            document=document,
            details={
                "document_id": document_id,
                "title": document_title,
                "filename": filename,
            },
        )

        # DocumentShare records are removed through CASCADE.
        document.delete()

        # Delete physical file only after successful DB commit.
        if file_name:
            def remove_physical_file():
                try:
                    storage.delete(file_name)
                except Exception:
                    logger.exception(
                        "Document record %s was deleted, but physical "
                        "file cleanup failed: %s",
                        document_id,
                        file_name,
                    )

            transaction.on_commit(remove_physical_file)

    return document_id