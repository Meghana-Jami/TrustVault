from django.db import migrations


def install_audit_protection(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_update
            BEFORE UPDATE ON documents_auditlog
            BEGIN
                SELECT RAISE(ABORT, 'Audit logs cannot be modified.');
            END;
        """)
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_delete
            BEFORE DELETE ON documents_auditlog
            BEGIN
                SELECT RAISE(ABORT, 'Audit logs cannot be deleted.');
            END;
        """)
        return

    if vendor == "postgresql":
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
        schema_editor.execute("""
            CREATE FUNCTION documents_reject_audit_log_delete()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'Audit logs cannot be deleted.';
            END;
            $$ LANGUAGE plpgsql;
        """)
        schema_editor.execute("""
            CREATE TRIGGER prevent_audit_log_delete
            BEFORE DELETE ON documents_auditlog
            FOR EACH ROW
            EXECUTE FUNCTION documents_reject_audit_log_delete();
        """)
        return

    raise RuntimeError(f"Unsupported database vendor for audit protection: {vendor}")


def remove_audit_protection(apps, schema_editor):
    vendor = schema_editor.connection.vendor

    if vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update;")
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_delete;")
    elif vendor == "postgresql":
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_update ON documents_auditlog;")
        schema_editor.execute("DROP TRIGGER IF EXISTS prevent_audit_log_delete ON documents_auditlog;")
        schema_editor.execute("DROP FUNCTION IF EXISTS documents_reject_audit_log_update();")
        schema_editor.execute("DROP FUNCTION IF EXISTS documents_reject_audit_log_delete();")
    else:
        raise RuntimeError(f"Unsupported database vendor for audit protection: {vendor}")


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0003_alter_document_file"),
    ]

    operations = [
        migrations.RunPython(install_audit_protection, remove_audit_protection),
    ]
