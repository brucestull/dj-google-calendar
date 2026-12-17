"""Copy events from Google Calendar into the database.

    python manage.py sync_google_calendar
    python manage.py sync_google_calendar --dry-run
    python manage.py sync_google_calendar --days-back 0 --days-ahead 90

Read-only towards Google. Safe to run repeatedly: events are matched by
Google's own id. Events deleted in Google are deleted here too, but only
inside the time window being synced.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from dj_google_calendar.google import GoogleCalendarError, build_service
from dj_google_calendar.models import CalendarEvent
from dj_google_calendar.sync import sync_events


class Command(BaseCommand):
    help = "Copy events from Google Calendar into the database (read-only towards Google)."

    def add_arguments(self, parser):
        parser.add_argument("--days-back", type=int, default=7, help="Default: 7.")
        parser.add_argument("--days-ahead", type=int, default=30, help="Default: 30.")
        parser.add_argument(
            "--dry-run", action="store_true", help="Report what would change, without saving."
        )

    def handle(self, *args, **options):
        token_file = getattr(settings, "DJ_GOOGLE_CALENDAR_TOKEN_FILE", "")
        if not token_file:
            raise CommandError("Set DJ_GOOGLE_CALENDAR_TOKEN_FILE to the path of your login file.")
        if options["days_back"] < 0 or options["days_ahead"] < 0:
            raise CommandError("--days-back and --days-ahead cannot be negative.")

        now = timezone.now()
        try:
            result = sync_events(
                build_service(token_file),
                getattr(settings, "DJ_GOOGLE_CALENDAR_ID", "primary"),
                now - timedelta(days=options["days_back"]),
                now + timedelta(days=options["days_ahead"]),
                dry_run=options["dry_run"],
            )
        except GoogleCalendarError as exc:
            raise CommandError(f"{exc}\nNothing was changed.")

        prefix = "DRY RUN - nothing saved. " if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix}{result.created} created, {result.updated} updated, "
                f"{result.unchanged} unchanged, {result.deleted} deleted. "
                f"Total in database: {CalendarEvent.objects.count()}."
            )
        )
