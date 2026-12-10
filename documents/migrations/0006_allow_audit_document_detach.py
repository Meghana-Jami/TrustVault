from django.db import migrations


def allow_document_detach(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update;")
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_update
            BEFORE UPDATE ON documents_auditlog
            WHEN NOT (
                OLD.document_id IS NOT NULL
                AND NEW.document_id IS NULL
                AND OLD.id IS NEW.id
                AND OLD.actor_id IS NEW.actor_id
                AND OLD.action IS NEW.action
                AND OLD.document_id_snapshot IS NEW.document_id_snapshot
                AND OLD.timestamp IS NEW.timestamp
                AND OLD.details IS NEW.details
                AND OLD.previous_hash IS NEW.previous_hash
                AND OLD.entry_hash IS NEW.entry_hash
            )
            BEGIN
                SELECT RAISE(ABORT, 'Audit logs cannot be modified.');
            END;
        """)
        return

    if vendor == "postgresql":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update ON documents_auditlog;")
        schema_editor.execute("DROP FUNCTION IF EXISTS documents_reject_audit_log_update();")
        schema_editor.execute("""
            CREATE FUNCTION documents_reject_audit_log_update()
            RETURNS trigger AS $$
            BEGIN
                IF NOT (
                    OLD.document_id IS NOT NULL
                    AND NEW.document_id IS NULL
                    AND OLD.id IS NOT DISTINCT FROM NEW.id
                    AND OLD.actor_id IS NOT DISTINCT FROM NEW.actor_id
                    AND OLD.action IS NOT DISTINCT FROM NEW.action
                    AND OLD.document_id_snapshot IS NOT DISTINCT FROM NEW.document_id_snapshot
                    AND OLD.timestamp IS NOT DISTINCT FROM NEW.timestamp
                    AND OLD.details IS NOT DISTINCT FROM NEW.details
                    AND OLD.previous_hash IS NOT DISTINCT FROM NEW.previous_hash
                    AND OLD.entry_hash IS NOT DISTINCT FROM NEW.entry_hash
                ) THEN
                    RAISE EXCEPTION 'Audit logs cannot be modified.';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
        """)
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_update
            BEFORE UPDATE ON documents_auditlog
            FOR EACH ROW
            EXECUTE FUNCTION documents_reject_audit_log_update();
        """)
        return

    raise RuntimeError(f"Unsupported database vendor for audit protection: {vendor}")


def restore_strict_update_protection(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update;")
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_update
            BEFORE UPDATE ON documents_auditlog
            BEGIN
                SELECT RAISE(ABORT, 'Audit logs cannot be modified.');
            END;
        """)
    elif vendor == "postgresql":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update ON documents_auditlog;")
        schema_editor.execute("DROP FUNCTION IF EXISTS documents_reject_audit_log_update();")
        schema_editor.execute("""
            CREATE FUNCTION documents_reject_audit_log_update()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'Audit logs cannot be modified.';
            END;
            $$ LANGUAGE plpgsql;
        """)
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_update
            BEFORE UPDATE ON documents_auditlog
            FOR EACH ROW
            EXECUTE FUNCTION documents_reject_audit_log_update();
        """)
    else:
        raise RuntimeError(f"Unsupported database vendor for audit protection: {vendor}")


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0005_auditchainhead"),
    ]

    operations = [
        migrations.RunPython(allow_document_detach, restore_strict_update_protection),
    ]