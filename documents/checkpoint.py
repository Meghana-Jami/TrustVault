
import hashlib
import hmac
import json

from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .models import AuditLog
from .audit import verify_audit_chain


def calculate_checkpoint_signature(last_entry_id, last_entry_hash):
    secret = settings.AUDIT_CHECKPOINT_KEY

    if not secret:
        raise ImproperlyConfigured(
            "AUDIT_CHECKPOINT_KEY is not configured."
        )

    payload = {
        "last_entry_id": last_entry_id,
        "last_entry_hash": last_entry_hash,
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hmac.new(
        secret.encode("utf-8"),
        serialized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def create_checkpoint():
    if not verify_audit_chain():
        raise ValueError(
            "Cannot create checkpoint: audit chain is invalid."
        )

    latest_entry = AuditLog.objects.order_by("-id").first()

    if latest_entry:
        last_entry_id = latest_entry.id
        last_entry_hash = latest_entry.entry_hash
    else:
        last_entry_id = 0
        last_entry_hash = ""

    checkpoint = {
        "last_entry_id": last_entry_id,
        "last_entry_hash": last_entry_hash,
    }

    checkpoint["signature"] = calculate_checkpoint_signature(
        last_entry_id,
        last_entry_hash,
    )

    checkpoint_path = Path(settings.AUDIT_CHECKPOINT_FILE)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = checkpoint_path.with_suffix(".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(checkpoint, file, indent=4)

    temporary_path.replace(checkpoint_path)

    return checkpoint


def verify_checkpoint():
    checkpoint_path = Path(settings.AUDIT_CHECKPOINT_FILE)

    if not checkpoint_path.exists():
        return False

    try:
        with open(checkpoint_path, "r", encoding="utf-8") as file:
            checkpoint = json.load(file)

        expected_signature = calculate_checkpoint_signature(
            checkpoint["last_entry_id"],
            checkpoint["last_entry_hash"],
        )

        return hmac.compare_digest(
            checkpoint["signature"],
            expected_signature,
        )

    except (OSError, ValueError, KeyError, TypeError):
        return False


def verify_audit_chain_against_checkpoint():
    if not verify_checkpoint():
        return False

    if not verify_audit_chain():
        return False

    checkpoint_path = Path(settings.AUDIT_CHECKPOINT_FILE)

    with open(checkpoint_path, "r", encoding="utf-8") as file:
        checkpoint = json.load(file)

    last_entry_id = checkpoint["last_entry_id"]
    last_entry_hash = checkpoint["last_entry_hash"]

    if last_entry_id == 0:
        return AuditLog.objects.count() == 0

    try:
        checkpoint_entry = AuditLog.objects.get(pk=last_entry_id)
    except AuditLog.DoesNotExist:
        return False

    return hmac.compare_digest(
        checkpoint_entry.entry_hash,
        last_entry_hash,
    )
