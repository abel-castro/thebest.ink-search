from django.contrib import admin, messages

from discovery.models import (
    AnotherRunIsRunning,
    DiscoveryRun,
    DiscoveryRunLog,
    DiscoveryRunResult,
    RunStatus,
)


class DiscoveryRunLogInline(admin.TabularInline):
    model = DiscoveryRunLog
    fields = ["created_at", "business", "action", "details"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class DiscoveryRunResultInline(admin.TabularInline):
    model = DiscoveryRunResult
    fields = ["business", "status"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(DiscoveryRun)
class DiscoveryRunAdmin(admin.ModelAdmin):
    list_display = ["place", "business_type", "status", "created_at", "completed_at"]
    list_filter = ["status", "business_type"]
    readonly_fields = [
        "status",
        "task_id",
        "error_message",
        "started_at",
        "completed_at",
    ]
    inlines = [DiscoveryRunResultInline, DiscoveryRunLogInline]
    actions = ["start_runs"]

    @admin.action(description="Start the selected pending runs")
    def start_runs(self, request, queryset):
        for run in queryset.filter(status=RunStatus.PENDING):
            try:
                run.start()
            except (AnotherRunIsRunning, ValueError) as exc:
                self.message_user(request, f"{run}: {exc}", level=messages.WARNING)
            else:
                self.message_user(request, f"{run}: started.")
