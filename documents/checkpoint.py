
import hashlib
import hmac
import json
import logging
import re

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.db import transaction


from .audit import verify_audit_chain
from .models import AuditChainHead
from .storage import PrivateFileSystemStorage


logger = logging.getLogger(__name__)

CHECKPOINT_DIRECTORY = "audit_checkpoints"
CHECKPOINT_FILENAME = re.compile(r"^(\d+)-([a-f0-9]{64})\.json$")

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

def get_checkpoint_storage():
    return PrivateFileSystemStorage()

@transaction.atomic
def create_checkpoint():
    # Serialize checkpoint creation across application processes.
    chain_head = (
        AuditChainHead.objects
        .select_for_update()
        .get(pk=1)
    )

    if not verify_audit_chain():
        raise ValueError(
            "Cannot create checkpoint: audit chain is invalid."
        )

    last_entry_id = chain_head.last_entry_id
    last_entry_hash = chain_head.last_entry_hash

    checkpoint = {
        "last_entry_id": last_entry_id,
        "last_entry_hash": last_entry_hash,
    }

    checkpoint["signature"] = calculate_checkpoint_signature(
        last_entry_id,
        last_entry_hash,
    )

    filename = (
        f"{last_entry_id:020d}-{last_entry_hash or '0' * 64}.json"
    )

    checkpoint_path = f"{CHECKPOINT_DIRECTORY}/{filename}"
    storage = get_checkpoint_storage()

    # Reuse an existing checkpoint only if its signature is valid
    # and its contents match the current chain head.
    if storage.exists(checkpoint_path):
        with storage.open(checkpoint_path, "rb") as file:
            existing = json.load(file)

        if (
            existing.get("last_entry_id") != last_entry_id
            or existing.get("last_entry_hash") != last_entry_hash
            or not hmac.compare_digest(
                str(existing.get("signature", "")),
                checkpoint["signature"],
            )
        ):
            raise ValueError(
                "Existing checkpoint does not match the audit chain."
            )

        return existing

    content = json.dumps(
        checkpoint,
        sort_keys=True,
        indent=4,
    ).encode("utf-8")

    storage.save(
        checkpoint_path,
        ContentFile(content),
    )

    logger.info(
        "Audit checkpoint created for entry %s.",
        last_entry_id,
    )

    return checkpoint

def get_latest_checkpoint():
    storage = get_checkpoint_storage()

    try:
        _, filenames = storage.listdir(CHECKPOINT_DIRECTORY)
    except (OSError, FileNotFoundError):
        return None

    valid_files = []

    for filename in filenames:
        match = CHECKPOINT_FILENAME.match(filename)

        if match:
            valid_files.append(
                (int(match.group(1)), filename)
            )

    if not valid_files:
        return None

    _, latest_filename = max(valid_files, key=lambda item: item[0])

    checkpoint_path = (
        f"{CHECKPOINT_DIRECTORY}/{latest_filename}"
    )

    try:
        with storage.open(checkpoint_path, "rb") as file:
            checkpoint = json.load(file)

        expected_filename = (
            f"{checkpoint['last_entry_id']:020d}-"
            f"{checkpoint['last_entry_hash'] or '0' * 64}.json"
        )

        if latest_filename != expected_filename:
            return None

        expected_signature = calculate_checkpoint_signature(
            checkpoint["last_entry_id"],
            checkpoint["last_entry_hash"],
        )

        if not hmac.compare_digest(
            checkpoint["signature"],
            expected_signature,
        ):
            return None

        return checkpoint

    except Exception:
        logger.exception("Failed to read or verify audit checkpoint.")
        return None


def verify_checkpoint():
    return get_latest_checkpoint() is not None


def verify_audit_chain_against_checkpoint():
    checkpoint = get_latest_checkpoint()

    if checkpoint is None:
        return False

    if not verify_audit_chain():
        return False

    chain_head = AuditChainHead.objects.filter(pk=1).first()

    if chain_head is None:
        return False

    return (
        checkpoint["last_entry_id"] == chain_head.last_entry_id
        and hmac.compare_digest(
            checkpoint["last_entry_hash"],
            chain_head.last_entry_hash,
        )
    )
