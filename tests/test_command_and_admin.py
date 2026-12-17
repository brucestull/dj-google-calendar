from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from dj_google_calendar.models import CalendarEvent

from .fakes import FakeService, timed

BUILD = "dj_google_calendar.management.commands.sync_google_calendar.build_service"


def run(service, *args):
    out = StringIO()
    with patch(BUILD, return_value=service):
        call_command("sync_google_calendar", *args, stdout=out)
    return out.getvalue()


@override_settings(DJ_GOOGLE_CALENDAR_TOKEN_FILE="/some/token.json")
class CommandTests(TestCase):
    def test_sync_then_dry_run(self):
        self.assertIn("1 created, 0 updated, 0 unchanged, 0 deleted. Total in database: 1.", run(FakeService([timed()])))
        self.assertIn("DRY RUN - nothing saved. 1 created", run(FakeService([timed("b")]), "--dry-run"))
        self.assertEqual(CalendarEvent.objects.count(), 1)

    @override_settings(DJ_GOOGLE_CALENDAR_ID="work")
    def test_calendar_setting(self):
        service = FakeService([timed()])
        run(service)
        self.assertEqual(service.calls[0]["calendarId"], "work")

    def test_errors(self):
        with self.assertRaisesMessage(CommandError, "Nothing was changed."):
            run(FakeService(error=TimeoutError("timed out")))
        with self.assertRaisesMessage(CommandError, "cannot be negative"):
            run(FakeService(), "--days-back", "-1")
        with override_settings(DJ_GOOGLE_CALENDAR_TOKEN_FILE=""):
            with self.assertRaisesMessage(CommandError, "Set DJ_GOOGLE_CALENDAR_TOKEN_FILE"):
                run(FakeService())


class AdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("boss", "b@example.com", "pw"))
        now = timezone.now()
        common = {"calendar_id": "primary", "time_zone": "America/New_York"}
        self.past = CalendarEvent.objects.create(
            google_event_id="p", summary="Old thing", start_at=now - timedelta(days=2),
            end_at=now - timedelta(days=1), **common)
        self.next = CalendarEvent.objects.create(
            google_event_id="n", start_at=now + timedelta(days=1), end_at=now + timedelta(days=2),
            html_link="https://www.google.com/calendar/event?eid=1", **common)
        self.list_url = reverse("admin:dj_google_calendar_calendarevent_changelist")

    def test_list_filter_and_search(self):
        for query, old, untitled in [({}, True, True), ({"time": "upcoming"}, False, True),
                                     ({"time": "past"}, True, False), ({"q": "Old"}, True, False)]:
            with self.subTest(query=query):
                text = self.client.get(self.list_url, query).content.decode()
                self.assertEqual("Old thing" in text, old)
                self.assertEqual("(no title)" in text, untitled)

    def test_detail_page_is_view_only(self):
        url = reverse("admin:dj_google_calendar_calendarevent_change", args=[self.next.pk])
        self.assertContains(self.client.get(url), "Open in Google Calendar")
        self.assertNotContains(self.client.get(url), 'name="_save"')
        self.assertEqual(self.client.post(url, {}).status_code, 403)
        url = reverse("admin:dj_google_calendar_calendarevent_change", args=[self.past.pk])
        self.assertNotContains(self.client.get(url), "Open in Google Calendar")
        self.assertEqual(self.client.get(reverse("admin:dj_google_calendar_calendarevent_add")).status_code, 403)
        url = reverse("admin:dj_google_calendar_calendarevent_delete", args=[self.past.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
