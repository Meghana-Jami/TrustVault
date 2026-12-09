from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "actor",
        "action",
        "document_id_snapshot",
        "timestamp",
    )

    list_filter = ("action", "timestamp")
    search_fields = ("actor__username", "document_id_snapshot")
    ordering = ("-id",)

    readonly_fields = (
        "actor",
        "action",
        "document",
        "document_id_snapshot",
        "timestamp",
        "details",
        "previous_hash",
        "entry_hash",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False