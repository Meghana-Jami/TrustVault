
from django.db import migrations, models


def seed_audit_chain_head(apps, schema_editor):
    AuditLog = apps.get_model("documents", "AuditLog")
    AuditChainHead = apps.get_model("documents", "AuditChainHead")

    db_alias = schema_editor.connection.alias

    latest_entry = (
        AuditLog.objects.using(db_alias)
        .order_by("-id")
        .first()
    )

    if latest_entry:
        AuditChainHead.objects.using(db_alias).create(
            pk=1,
            last_entry_id=latest_entry.pk,
            last_entry_hash=latest_entry.entry_hash,
        )
    else:
        AuditChainHead.objects.using(db_alias).create(
            pk=1,
            last_entry_id=0,
            last_entry_hash="",
        )


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0004_protect_audit_log"),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditChainHead",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("last_entry_id", models.PositiveBigIntegerField(default=0)),
                ("last_entry_hash", models.CharField(blank=True, max_length=64)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.RunPython(
            seed_audit_chain_head,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
