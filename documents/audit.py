
import hashlib
import json
import logging

from django.db import transaction

from .models import AuditChainHead, AuditLog


logger = logging.getLogger(__name__)


def create_checkpoint_after_commit():
    """
    Create a signed checkpoint only after the audit transaction commits.
    Checkpoint failures must not undo an already committed audit event.
    """
    try:
        from .checkpoint import create_checkpoint

        create_checkpoint()

    except Exception:
        logger.exception(
            "Audit checkpoint creation failed after database commit."
        )


def calculate_entry_hash(
    actor_id,
    action,
    document_id_snapshot,
    timestamp,
    details,
    previous_hash,
):
    payload = {
        "actor_id": actor_id,
        "action": action,
        "document_id_snapshot": document_id_snapshot,
        "timestamp": timestamp.isoformat(),
        "details": details,
        "previous_hash": previous_hash,
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


@transaction.atomic
def create_audit_log(
    actor,
    action,
    document=None,
    details=None,
):
    details = details or {}

    # Lock the dedicated chain-head row.
    # PostgreSQL holds this lock until the transaction commits.
    chain_head = (
        AuditChainHead.objects
        .select_for_update()
        .get(pk=1)
    )

    previous_hash = chain_head.last_entry_hash

    entry = AuditLog(
        actor=actor,
        action=action,
        document=document,
        document_id_snapshot=(
            str(document.pk) if document else ""
        ),
        details=details,
        previous_hash=previous_hash,
    )

    entry.entry_hash = calculate_entry_hash(
        actor_id=entry.actor_id,
        action=entry.action,
        document_id_snapshot=entry.document_id_snapshot,
        timestamp=entry.timestamp,
        details=entry.details,
        previous_hash=entry.previous_hash,
    )

    entry.save(force_insert=True)

    # Update the chain head to point to the newly created entry.
    chain_head.last_entry_id = entry.pk
    chain_head.last_entry_hash = entry.entry_hash

    chain_head.save(
        update_fields=[
            "last_entry_id",
            "last_entry_hash",
            "updated_at",
        ]
    )

    # Schedule checkpoint creation after the outermost transaction commits.
    transaction.on_commit(
        create_checkpoint_after_commit,
        robust=True,
    )

    return entry


def verify_audit_chain():
    previous_hash = ""
    latest_entry_id = 0

    entries = AuditLog.objects.order_by("id")

    for entry in entries:
        expected_hash = calculate_entry_hash(
            actor_id=entry.actor_id,
            action=entry.action,
            document_id_snapshot=entry.document_id_snapshot,
            timestamp=entry.timestamp,
            details=entry.details,
            previous_hash=previous_hash,
        )

        if entry.previous_hash != previous_hash:
            return False

        if entry.entry_hash != expected_hash:
            return False

        previous_hash = entry.entry_hash
        latest_entry_id = entry.pk

    # Verify that the dedicated chain head matches the actual latest entry.
    chain_head = AuditChainHead.objects.filter(pk=1).first()

    if chain_head is None:
        return False

    if chain_head.last_entry_id != latest_entry_id:
        return False

    if chain_head.last_entry_hash != previous_hash:
        return False

    return True
