"""Copy events from Google into the database (one way: Google to Django)."""

from dataclasses import dataclass
from datetime import datetime, time

from django.db import transaction
from django.utils.dateparse import parse_date, parse_datetime

from .google import fetch_events
from .models import CalendarEvent, get_zone


@dataclass
class SyncResult:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0


def event_values(item, time_zone):
    """Turn one Google event into CalendarEvent field values."""
    all_day = "date" in item["start"]
    if all_day:
        zone = get_zone(time_zone)
        start, end = (
            datetime.combine(parse_date(item[key]["date"]), time.min, tzinfo=zone)
            for key in ("start", "end")
        )
    else:
        start, end = (parse_datetime(item[key]["dateTime"]) for key in ("start", "end"))
    return {
        "summary": item.get("summary", ""),
        "location": item.get("location", ""),
        "description": item.get("description", ""),
        "all_day": all_day,
        "start_at": start,
        "end_at": end,
        "time_zone": time_zone,
        "html_link": item.get("htmlLink", ""),
    }


def sync_events(service, calendar_id, time_min, time_max, dry_run=False):
    """Make the local copy of this time window match Google.

    Everything is read from Google first, so if that fails nothing changes here.
    Events outside the window are left alone.
    """
    items, time_zone = fetch_events(service, calendar_id, time_min, time_max)
    result = SyncResult()
    with transaction.atomic():
        local = CalendarEvent.objects.filter(calendar_id=calendar_id)
        seen = []
        for item in items:
            values = event_values(item, time_zone)
            seen.append(item["id"])
            event = local.filter(google_event_id=item["id"]).first()
            if event is None:
                CalendarEvent.objects.create(
                    calendar_id=calendar_id, google_event_id=item["id"], **values
                )
                result.created += 1
            elif any(getattr(event, name) != value for name, value in values.items()):
                for name, value in values.items():
                    setattr(event, name, value)
                event.save()
                result.updated += 1
            else:
                result.unchanged += 1
        # Same rule Google uses for the window: ends after it opens, starts before it closes.
        gone = local.filter(end_at__gt=time_min, start_at__lt=time_max).exclude(
            google_event_id__in=seen
        )
        result.deleted = gone.delete()[0]
        if dry_run:
            transaction.set_rollback(True)
    return result
