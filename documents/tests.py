
import io

from django.test import TestCase
from django.contrib.auth.models import User, AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from unittest.mock import patch

from .forms import DocumentUploadForm
from .models import (
    AuditLog,
    AuditChainHead,
    Document,
    DocumentShare,
)
from .audit import create_audit_log, verify_audit_chain
from .permissions import (
    can_view_document,
    can_download_document,
    can_manage_sharing,
)
from .services import (
    share_document,
    revoke_document_share,
)


def make_valid_pdf():
    """Create a genuine minimal PDF for document-validation tests."""
    from pypdf import PdfWriter

    buffer = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(buffer)
    return buffer.getvalue()


class AuditChainTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="audit_test_user",
            password="TestPassword123!",
        )

    def test_create_audit_log(self):
        entry = create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"test": "basic_creation"},
        )

        self.assertIsNotNone(entry.pk)
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.action, AuditLog.Action.LOGIN)
        self.assertTrue(entry.entry_hash)

    def test_chain_head_updates_after_new_entry(self):
        entry = create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"test": "head_update"},
        )

        head = AuditChainHead.objects.get(pk=1)

        self.assertEqual(head.last_entry_id, entry.pk)
        self.assertEqual(head.last_entry_hash, entry.entry_hash)

    def test_multiple_entries_form_valid_hash_chain(self):
        first_entry = create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"sequence": 1},
        )

        second_entry = create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"sequence": 2},
        )

        self.assertEqual(
            second_entry.previous_hash,
            first_entry.entry_hash,
        )

        self.assertTrue(verify_audit_chain())

    def test_verification_detects_chain_head_mismatch(self):
        create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"test": "head_tampering"},
        )

        head = AuditChainHead.objects.get(pk=1)
        head.last_entry_hash = "0" * 64
        head.save(update_fields=["last_entry_hash"])

        self.assertFalse(verify_audit_chain())

    def test_audit_log_cannot_be_modified_or_deleted(self):
        entry = create_audit_log(
            actor=self.user,
            action=AuditLog.Action.LOGIN,
            details={"test": "immutability"},
        )

        entry.details = {"tampered": True}

        with self.assertRaises(ValueError):
            entry.save()

        with self.assertRaises(ValueError):
            entry.delete()

    def test_checkpoint_is_created_after_audit_transaction_commits(self):
        with patch("documents.checkpoint.create_checkpoint") as mock_checkpoint:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                create_audit_log(
                    actor=self.user,
                    action=AuditLog.Action.LOGIN,
                    details={"test": "checkpoint_callback"},
                )

        self.assertEqual(len(callbacks), 1)
        mock_checkpoint.assert_called_once_with()


class DocumentPermissionTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner",
            password="TestPassword123!",
        )

        self.viewer = User.objects.create_user(
            username="viewer",
            password="TestPassword123!",
        )

        self.downloader = User.objects.create_user(
            username="downloader",
            password="TestPassword123!",
        )

        self.outsider = User.objects.create_user(
            username="outsider",
            password="TestPassword123!",
        )

        self.document = Document.objects.create(
            owner=self.owner,
            title="Permission Test Document",
            file="",
            original_filename="test.pdf",
        )

    def test_owner_has_full_access(self):
        self.assertTrue(
            can_view_document(self.owner, self.document)
        )
        self.assertTrue(
            can_download_document(self.owner, self.document)
        )
        self.assertTrue(
            can_manage_sharing(self.owner, self.document)
        )

    def test_view_permission_allows_view_but_not_download(self):
        DocumentShare.objects.create(
            document=self.document,
            shared_with=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        self.assertTrue(
            can_view_document(self.viewer, self.document)
        )
        self.assertFalse(
            can_download_document(self.viewer, self.document)
        )
        self.assertFalse(
            can_manage_sharing(self.viewer, self.document)
        )

    def test_download_permission_allows_view_and_download(self):
        DocumentShare.objects.create(
            document=self.document,
            shared_with=self.downloader,
            permission=DocumentShare.Permission.DOWNLOAD,
        )

        self.assertTrue(
            can_view_document(self.downloader, self.document)
        )
        self.assertTrue(
            can_download_document(self.downloader, self.document)
        )
        self.assertFalse(
            can_manage_sharing(self.downloader, self.document)
        )

    def test_outsider_has_no_access(self):
        self.assertFalse(
            can_view_document(self.outsider, self.document)
        )
        self.assertFalse(
            can_download_document(self.outsider, self.document)
        )
        self.assertFalse(
            can_manage_sharing(self.outsider, self.document)
        )

    def test_revoked_share_has_no_access(self):
        share = DocumentShare.objects.create(
            document=self.document,
            shared_with=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        share.revoked_at = timezone.now()
        share.save(update_fields=["revoked_at"])

        self.assertFalse(
            can_view_document(self.viewer, self.document)
        )
        self.assertFalse(
            can_download_document(self.viewer, self.document)
        )

    def test_anonymous_user_has_no_access(self):
        anonymous = AnonymousUser()

        self.assertFalse(
            can_view_document(anonymous, self.document)
        )
        self.assertFalse(
            can_download_document(anonymous, self.document)
        )
        self.assertFalse(
            can_manage_sharing(anonymous, self.document)
        )


class DocumentSharingServiceTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="service_owner",
            password="TestPassword123!",
        )

        self.viewer = User.objects.create_user(
            username="service_viewer",
            password="TestPassword123!",
        )

        self.outsider = User.objects.create_user(
            username="service_outsider",
            password="TestPassword123!",
        )

        self.document = Document.objects.create(
            owner=self.owner,
            title="Service Test Document",
            file="",
            original_filename="service-test.pdf",
        )

    def test_owner_can_share_document(self):
        share = share_document(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        self.assertEqual(share.document, self.document)
        self.assertEqual(share.shared_with, self.viewer)
        self.assertEqual(
            share.permission,
            DocumentShare.Permission.VIEW,
        )
        self.assertIsNone(share.revoked_at)

        self.assertTrue(
            AuditLog.objects.filter(
                document=self.document,
                actor=self.owner,
                action=AuditLog.Action.SHARE,
            ).exists()
        )

    def test_non_owner_cannot_share_document(self):
        with self.assertRaises(PermissionDenied):
            share_document(
                owner=self.outsider,
                document=self.document,
                target_user=self.viewer,
                permission=DocumentShare.Permission.VIEW,
            )

        self.assertFalse(
            DocumentShare.objects.filter(
                document=self.document,
                shared_with=self.viewer,
            ).exists()
        )

    def test_owner_cannot_share_document_with_self(self):
        with self.assertRaises(ValidationError):
            share_document(
                owner=self.owner,
                document=self.document,
                target_user=self.owner,
                permission=DocumentShare.Permission.VIEW,
            )

    def test_invalid_sharing_permission_is_rejected(self):
        with self.assertRaises(ValidationError):
            share_document(
                owner=self.owner,
                document=self.document,
                target_user=self.viewer,
                permission="invalid",
            )

    def test_existing_share_permission_can_be_updated(self):
        original_share = share_document(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        updated_share = share_document(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
            permission=DocumentShare.Permission.DOWNLOAD,
        )

        self.assertEqual(original_share.pk, updated_share.pk)
        self.assertEqual(
            updated_share.permission,
            DocumentShare.Permission.DOWNLOAD,
        )

        self.assertEqual(
            DocumentShare.objects.filter(
                document=self.document,
                shared_with=self.viewer,
                revoked_at__isnull=True,
            ).count(),
            1,
        )

    def test_owner_can_revoke_share_and_access_is_removed(self):
        share = share_document(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        revoked_share = revoke_document_share(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
        )

        self.assertEqual(revoked_share.pk, share.pk)
        self.assertIsNotNone(revoked_share.revoked_at)

        self.assertFalse(
            can_view_document(self.viewer, self.document)
        )
        self.assertFalse(
            can_download_document(self.viewer, self.document)
        )

        self.assertTrue(
            AuditLog.objects.filter(
                document=self.document,
                actor=self.owner,
                action=AuditLog.Action.REVOKE,
            ).exists()
        )

    def test_non_owner_cannot_revoke_share(self):
        share_document(
            owner=self.owner,
            document=self.document,
            target_user=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        with self.assertRaises(PermissionDenied):
            revoke_document_share(
                owner=self.outsider,
                document=self.document,
                target_user=self.viewer,
            )

        share = DocumentShare.objects.get(
            document=self.document,
            shared_with=self.viewer,
            revoked_at__isnull=True,
        )

        self.assertIsNone(share.revoked_at)

    def test_revoking_nonexistent_share_is_rejected(self):
        with self.assertRaises(ValidationError):
            revoke_document_share(
                owner=self.owner,
                document=self.document,
                target_user=self.viewer,
            )


class DocumentEndpointTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="endpoint_owner",
            password="TestPassword123!",
        )

        self.viewer = User.objects.create_user(
            username="endpoint_viewer",
            password="TestPassword123!",
        )

        self.downloader = User.objects.create_user(
            username="endpoint_downloader",
            password="TestPassword123!",
        )

        self.outsider = User.objects.create_user(
            username="endpoint_outsider",
            password="TestPassword123!",
        )

        pdf_content = make_valid_pdf()

        uploaded_file = SimpleUploadedFile(
            "endpoint-test.pdf",
            pdf_content,
            content_type="application/pdf",
        )

        self.document = Document.objects.create(
            owner=self.owner,
            title="Endpoint Test Document",
            file=uploaded_file,
            original_filename="endpoint-test.pdf",
        )

        self.viewer_share = DocumentShare.objects.create(
            document=self.document,
            shared_with=self.viewer,
            permission=DocumentShare.Permission.VIEW,
        )

        self.downloader_share = DocumentShare.objects.create(
            document=self.document,
            shared_with=self.downloader,
            permission=DocumentShare.Permission.DOWNLOAD,
        )

        self.view_url = reverse(
            "documents:view_document",
            args=[self.document.pk],
        )

        self.preview_url = reverse(
            "documents:preview_page",
            args=[self.document.pk, 1],
        )

        self.download_url = reverse(
            "documents:download_document",
            args=[self.document.pk],
        )

        self.delete_url = reverse(
            "documents:delete_document",
            args=[self.document.pk],
        )

    def tearDown(self):
        if self.document.file:
            self.document.file.delete(save=False)

        super().tearDown()

    def test_unauthenticated_users_are_redirected(self):
        view_response = self.client.get(self.view_url)
        download_response = self.client.get(self.download_url)

        self.assertEqual(view_response.status_code, 302)
        self.assertEqual(download_response.status_code, 302)

        self.assertIn(
            "/documents/login/",
            view_response.url,
        )

        self.assertIn(
            "/documents/login/",
            download_response.url,
        )

    def test_outsider_cannot_view_or_download(self):
        self.client.force_login(self.outsider)

        view_response = self.client.get(self.view_url)
        download_response = self.client.get(self.download_url)

        self.assertEqual(view_response.status_code, 403)
        self.assertEqual(download_response.status_code, 403)

    def test_view_only_user_can_view_but_cannot_download(self):
        self.client.force_login(self.viewer)

        view_response = self.client.get(self.view_url)
        self.assertEqual(view_response.status_code, 200)
        self.assertEqual(
            view_response["Content-Type"],
            "text/html; charset=utf-8",
        )
        self.assertContains(view_response, "View-only preview")
        view_response.close()

        preview_response = self.client.get(self.preview_url)
        self.assertEqual(preview_response.status_code, 200)
        self.assertEqual(preview_response["Content-Type"], "image/png")
        preview_response.close()

        download_response = self.client.get(self.download_url)
        self.assertEqual(download_response.status_code, 403)

    def test_download_permission_allows_view_and_download(self):
        self.client.force_login(self.downloader)

        view_response = self.client.get(self.view_url)
        self.assertEqual(view_response.status_code, 200)
        view_response.close()

        download_response = self.client.get(self.download_url)

        self.assertEqual(download_response.status_code, 200)
        self.assertTrue(
            download_response["Content-Disposition"].startswith(
                "attachment;"
            )
        )
        self.assertEqual(
            download_response["Content-Type"],
            "application/octet-stream",
        )
        download_response.close()

    def test_revoked_user_cannot_access_old_urls(self):
        self.client.force_login(self.viewer)

        self.viewer_share.revoked_at = timezone.now()
        self.viewer_share.save(update_fields=["revoked_at"])

        view_response = self.client.get(self.view_url)
        download_response = self.client.get(self.download_url)

        self.assertEqual(view_response.status_code, 403)
        self.assertEqual(download_response.status_code, 403)

    def test_private_response_headers_are_set(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.view_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["X-Content-Type-Options"],
            "nosniff",
        )
        self.assertEqual(
            response["Cache-Control"],
            "private, no-store",
        )

        response.close()

    def test_non_owner_cannot_delete_document(self):
        self.client.force_login(self.outsider)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Document.objects.filter(
                pk=self.document.pk
            ).exists()
        )

        self.assertFalse(
            AuditLog.objects.filter(
                document_id_snapshot=str(self.document.pk),
                action=AuditLog.Action.DELETE,
                actor=self.outsider,
            ).exists()
        )

    def test_get_request_cannot_delete_document(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            Document.objects.filter(
                pk=self.document.pk
            ).exists()
        )


class DocumentUploadFormTests(TestCase):

    def test_valid_pdf_is_accepted(self):
        uploaded_file = SimpleUploadedFile(
            "report.pdf",
            make_valid_pdf(),
            content_type="application/pdf",
        )

        form = DocumentUploadForm(
            data={"title": "Test Report"},
            files={"file": uploaded_file},
        )

        self.assertTrue(form.is_valid(), form.errors)


    def test_unsupported_extension_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "malware.exe",
            b"test content",
            content_type="application/octet-stream",
        )

        form = DocumentUploadForm(
            data={"title": "Test File"},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)

    def test_empty_file_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "empty.pdf",
            b"",
            content_type="application/pdf",
        )

        form = DocumentUploadForm(
            data={"title": "Empty File"},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)

    def test_file_over_10mb_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "large.pdf",
            b"x" * (10 * 1024 * 1024 + 1),
            content_type="application/pdf",
        )

        form = DocumentUploadForm(
            data={"title": "Large File"},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)

    def test_empty_title_is_rejected(self):
        uploaded_file = SimpleUploadedFile(
            "report.pdf",
            make_valid_pdf(),
            content_type="application/pdf",
        )

        form = DocumentUploadForm(
            data={"title": "   "},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)
