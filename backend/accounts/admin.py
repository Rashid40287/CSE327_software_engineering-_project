from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from campus.services.facade import facade  # [PATTERN: Facade]

from .models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute

admin.site.register(MobilityProfile)
admin.site.register(FavouritePlace)
admin.site.register(SavedRoute)


@admin.register(ObstacleReport)
class ObstacleReportAdmin(admin.ModelAdmin):
    """UC-20 Verify Obstacle Report, UC-21 Reject Obstacle Report (through the Facade)."""

    list_display = ("id", "reporter", "target", "status", "created_at", "obstacle")
    list_filter = ("status",)
    readonly_fields = ("reporter", "path", "lift", "description", "status", "obstacle",
                       "reviewed_by", "created_at", "reviewed_at")
    actions = ["verify_selected", "verify_as_new_selected", "reject_selected"]

    def has_add_permission(self, request):
        return False  # reports come from users via the API

    def _run(self, request, queryset, fn, verb):
        done = 0
        for report in queryset:
            try:
                fn(report)
                done += 1
            except ValidationError as e:
                self.message_user(request, f"Report #{report.pk}: {'; '.join(e.messages)}", messages.WARNING)
        self.message_user(request, f"{verb} {done} report(s).")

    @admin.action(description="Verify (merge into an existing effective obstacle on the same target)")
    def verify_selected(self, request, queryset):
        self._run(request, queryset, lambda r: facade.verify_report(request.user, r, merge=True), "Verified")

    @admin.action(description="Verify as a new obstacle")
    def verify_as_new_selected(self, request, queryset):
        self._run(request, queryset, lambda r: facade.verify_report(request.user, r, merge=False), "Verified")

    @admin.action(description="Reject selected reports")
    def reject_selected(self, request, queryset):
        self._run(request, queryset, lambda r: facade.reject_report(request.user, r), "Rejected")
