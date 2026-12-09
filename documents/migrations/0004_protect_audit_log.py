from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0003_alter_document_file"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE TRIGGER prevent_audit_log_update
                BEFORE UPDATE ON documents_auditlog
                BEGIN
                    SELECT RAISE(ABORT, 'Audit logs cannot be modified.');
                END;
            """,
            reverse_sql="""
                DROP TRIGGER IF EXISTS prevent_audit_log_update;
            """,
        ),
        migrations.RunSQL(
            sql="""
                CREATE TRIGGER prevent_audit_log_delete
                BEFORE DELETE ON documents_auditlog
                BEGIN
                    SELECT RAISE(ABORT, 'Audit logs cannot be deleted.');
                END;
            """,
            reverse_sql="""
                DROP TRIGGER IF EXISTS prevent_audit_log_delete;
            """,
        ),
    ]