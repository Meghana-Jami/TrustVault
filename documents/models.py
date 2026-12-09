
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from .storage import PrivateFileSystemStorage


class Document(models.Model):
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='owned_documents'
    )

    title = models.CharField(max_length=255)

    file = models.FileField(
        storage=PrivateFileSystemStorage(),
        upload_to='private_documents/',
    )

    original_filename = models.CharField(max_length=255)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class DocumentShare(models.Model):

    class Permission(models.TextChoices):
        VIEW = 'view', 'View'
        DOWNLOAD = 'download', 'Download'

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='shares'
    )

    shared_with = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='received_shares'
    )

    permission = models.CharField(
        max_length=10,
        choices=Permission.choices
    )

    created_at = models.DateTimeField(auto_now_add=True)

    revoked_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['document', 'shared_with'],
                condition=models.Q(revoked_at__isnull=True),
                name='unique_active_document_share'
            )
        ]

    def __str__(self):
        return (
            f"{self.document.title} shared with "
            f"{self.shared_with.username}"
        )


class AuditLog(models.Model):

    class Action(models.TextChoices):
        LOGIN = 'login', 'Login'
        UPLOAD = 'upload', 'Upload'
        SHARE = 'share', 'Share'
        REVOKE = 'revoke', 'Revoke'
        VIEW = 'view', 'View'
        DOWNLOAD = 'download', 'Download'
        DELETE = 'delete', 'Delete'

    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='audit_actions'
    )

    action = models.CharField(
        max_length=20,
        choices=Action.choices
    )

    document = models.ForeignKey(
        Document,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )

    document_id_snapshot = models.CharField(
        max_length=64,
        blank=True
    )

    timestamp = models.DateTimeField(
        default=timezone.now,
        editable=False
    )

    details = models.JSONField(default=dict, blank=True)

    previous_hash = models.CharField(
        max_length=64,
        blank=True
    )

    entry_hash = models.CharField(
        max_length=64,
        blank=True
    )

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise ValueError("Audit log entries cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit log entries cannot be deleted.")

    def __str__(self):
        return f"{self.action} by {self.actor.username}"


class AuditChainHead(models.Model):
    """
    Stores the latest audit-chain position.
    A single row is locked during audit-log creation.
    """

    last_entry_id = models.PositiveBigIntegerField(default=0)

    last_entry_hash = models.CharField(
        max_length=64,
        blank=True,
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Audit chain head: {self.last_entry_id}"
