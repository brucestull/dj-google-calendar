from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import CalendarEvent


class UpcomingFilter(admin.SimpleListFilter):
    title = "time"
    parameter_name = "time"

    def lookups(self, request, model_admin):
        return [("upcoming", "Now and upcoming"), ("past", "Past")]

    def queryset(self, request, queryset):
        if self.value() == "upcoming":
            return queryset.filter(end_at__gte=timezone.now())
        if self.value() == "past":
            return queryset.filter(end_at__lt=timezone.now())
        return queryset


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    """View only: changes made here would be overwritten by the next sync."""

    list_display = ["title", "when", "location"]
    list_filter = [UpcomingFilter, "all_day"]
    search_fields = ["summary", "location", "description"]
    fields = [
        "title",
        "when",
        "time_zone",
        "location",
        "description",
        "google_link",
        "created_at",
        "updated_at",
    ]

    @admin.display(ordering="summary")
    def title(self, obj):
        return obj.summary or "(no title)"

    @admin.display(ordering="start_at")
    def when(self, obj):
        return obj.when

    @admin.display(description="Google")
    def google_link(self, obj):
        if not obj.html_link:
            return "-"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open in Google Calendar</a>', obj.html_link
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
