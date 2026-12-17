from datetime import timedelta, timezone
from zoneinfo import ZoneInfo

from django.db import models


class CalendarEvent(models.Model):
    """A local, read-only copy of one Google Calendar event.

    Google is the source of truth: ``sync_google_calendar`` creates, updates
    and deletes these rows. Each occurrence of a repeating event is its own row.
    """

    calendar_id = models.CharField(max_length=255)
    google_event_id = models.CharField(max_length=1024)
    # Google sets no length limit on these, so they are TextFields.
    summary = models.TextField("title", blank=True)
    location = models.TextField(blank=True)
    description = models.TextField(blank=True)
    all_day = models.BooleanField(default=False)
    # For all-day events these are midnight in time_zone, and end_at is the
    # midnight AFTER the last day (the way Google sends it).
    start_at = models.DateTimeField(db_index=True)
    end_at = models.DateTimeField()
    time_zone = models.CharField(
        max_length=64, default="UTC", help_text="The calendar's time zone, used for display."
    )
    html_link = models.URLField("Google link", max_length=2000, blank=True)
    created_at = models.DateTimeField("first copied", auto_now_add=True)
    updated_at = models.DateTimeField("last changed here", auto_now=True)

    class Meta:
        ordering = ["start_at", "end_at", "pk"]
        constraints = [
            # Title + time is not enough: two events can share both.
            models.UniqueConstraint(
                fields=["calendar_id", "google_event_id"],
                name="dj_google_calendar_unique_event",
            )
        ]

    def __str__(self):
        return f"{self.summary or '(no title)'} ({self.when})"

    @property
    def when(self):
        """Start and end as text, in the calendar's own time zone."""
        zone = get_zone(self.time_zone)
        start, end = self.start_at.astimezone(zone), self.end_at.astimezone(zone)
        day, clock = "%a %b %d, %Y", "%I:%M %p"
        if self.all_day:
            last = end.date() - timedelta(days=1)
            if last <= start.date():
                return f"{start:{day}} (all day)"
            return f"{start:{day}} to {last:{day}} (all day)"
        if start.date() == end.date():
            return f"{start:{day} {clock}} to {end:{clock}}"
        return f"{start:{day} {clock}} to {end:{day} {clock}}"


def get_zone(name):
    """The named time zone, or UTC if the name is missing or unknown."""
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        return timezone.utc
