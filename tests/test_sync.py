from datetime import datetime, timezone

from django.db import IntegrityError, transaction
from django.test import TestCase

from dj_google_calendar.google import GoogleCalendarError
from dj_google_calendar.models import CalendarEvent
from dj_google_calendar.sync import sync_events

from .fakes import FakeService, all_day, timed

OPENS = datetime(2026, 6, 1, tzinfo=timezone.utc)
CLOSES = datetime(2026, 6, 30, tzinfo=timezone.utc)


def sync(service, calendar_id="primary", **kwargs):
    result = sync_events(service, calendar_id, OPENS, CLOSES, **kwargs)
    return (result.created, result.updated, result.unchanged, result.deleted)


class SyncTests(TestCase):
    def test_create_then_unchanged_then_updated(self):
        self.assertEqual(sync(FakeService([timed(), all_day()])), (2, 0, 0, 0))
        self.assertEqual(sync(FakeService([timed(), all_day()])), (0, 0, 2, 0))
        self.assertEqual(sync(FakeService([timed(location="Main St"), all_day()])), (0, 1, 1, 0))
        self.assertEqual(CalendarEvent.objects.get(google_event_id="e1").location, "Main St")

    def test_same_title_and_time_are_kept_as_two_events(self):
        self.assertEqual(sync(FakeService([timed("a"), timed("b")])), (2, 0, 0, 0))

    def test_event_removed_in_google_is_deleted(self):
        sync(FakeService([timed("a"), timed("b")]))
        self.assertEqual(sync(FakeService([timed("a")])), (0, 0, 1, 1))

    def test_events_outside_the_window_or_in_another_calendar_are_left_alone(self):
        old = timed("old", "2026-05-01T09:00:00Z", "2026-05-01T10:00:00Z")
        later = timed("later", "2026-07-01T09:00:00Z", "2026-07-01T10:00:00Z")
        sync(FakeService([old, later]))
        sync(FakeService([timed()]), calendar_id="work")
        self.assertEqual(sync(FakeService([])), (0, 0, 0, 0))
        self.assertEqual(CalendarEvent.objects.count(), 3)

    def test_reads_every_page_with_the_right_request(self):
        service = FakeService([timed("a")], [timed("b")], [timed("c")])
        self.assertEqual(sync(service), (3, 0, 0, 0))
        self.assertEqual([c["pageToken"] for c in service.calls], [None, "1", "2"])
        self.assertEqual(service.calls[0]["timeMin"], "2026-06-01T00:00:00+00:00")
        self.assertEqual(service.calls[0]["timeMax"], "2026-06-30T00:00:00+00:00")
        self.assertTrue(service.calls[0]["singleEvents"])

    def test_dry_run_saves_nothing(self):
        sync(FakeService([timed("a")]))
        self.assertEqual(sync(FakeService([timed("b")]), dry_run=True), (1, 0, 0, 1))
        self.assertEqual(CalendarEvent.objects.get().google_event_id, "a")

    def test_failed_read_changes_nothing(self):
        sync(FakeService([timed()]))
        with self.assertRaises(GoogleCalendarError):
            sync(FakeService(error=TimeoutError("timed out")))
        self.assertEqual(CalendarEvent.objects.count(), 1)

    def test_missing_optional_fields_and_very_long_text(self):
        item = timed(description="x" * 9000)
        del item["summary"]
        sync(FakeService([item]))
        event = CalendarEvent.objects.get()
        self.assertEqual((event.summary, event.location), ("", ""))
        self.assertEqual(len(event.description), 9000)


class ModelTests(TestCase):
    def when(self, item, **kwargs):
        CalendarEvent.objects.all().delete()
        sync(FakeService([item], **kwargs))
        return CalendarEvent.objects.get().when

    def test_when_uses_the_calendars_time_zone(self):
        utc = timed(start="2026-06-10T13:00:00Z", end="2026-06-10T14:00:00Z")
        self.assertEqual(self.when(utc), "Wed Jun 10, 2026 09:00 AM to 10:00 AM")

    def test_when_across_midnight(self):
        item = timed(start="2026-06-10T23:00:00-04:00", end="2026-06-11T01:00:00-04:00")
        self.assertEqual(self.when(item), "Wed Jun 10, 2026 11:00 PM to Thu Jun 11, 2026 01:00 AM")

    def test_when_all_day(self):
        self.assertEqual(self.when(all_day()), "Wed Jun 10, 2026 (all day)")
        three = all_day(end="2026-06-13")
        self.assertEqual(self.when(three), "Wed Jun 10, 2026 to Fri Jun 12, 2026 (all day)")

    def test_unknown_time_zone_falls_back_to_utc(self):
        self.assertEqual(self.when(timed(), time_zone="Nowhere/Land"), "Wed Jun 10, 2026 01:00 PM to 02:00 PM")

    def test_str(self):
        sync(FakeService([timed(summary="")]))
        self.assertEqual(str(CalendarEvent.objects.get()), "(no title) (Wed Jun 10, 2026 09:00 AM to 10:00 AM)")

    def test_same_google_id_cannot_be_stored_twice(self):
        sync(FakeService([timed()]))
        event = CalendarEvent.objects.get()
        event.pk = None
        with self.assertRaises(IntegrityError), transaction.atomic():
            event.save(force_insert=True)
