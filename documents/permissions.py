from .models import DocumentShare


def can_view_document(user, document):
    """Check whether the user can view the document."""

    if not user.is_authenticated:
        return False

    if document.owner_id == user.id:
        return True

    return DocumentShare.objects.filter(
        document=document,
        shared_with=user,
        permission__in=[
            DocumentShare.Permission.VIEW,
            DocumentShare.Permission.DOWNLOAD,
        ],
        revoked_at__isnull=True,
    ).exists()


def can_download_document(user, document):
    """Check whether the user can download the document."""

    if not user.is_authenticated:
        return False

    if document.owner_id == user.id:
        return True

    return DocumentShare.objects.filter(
        document=document,
        shared_with=user,
        permission=DocumentShare.Permission.DOWNLOAD,
        revoked_at__isnull=True,
    ).exists()


def can_manage_sharing(user, document):
    """Only the document owner can manage sharing."""

    if not user.is_authenticated:
        return False

    return document.owner_id == user.id