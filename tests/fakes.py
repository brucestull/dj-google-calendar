"""A stand-in for Google. The tests never use the network or a real login."""


def timed(event_id="e1", start="2026-06-10T09:00:00-04:00", end="2026-06-10T10:00:00-04:00", **extra):
    return {"id": event_id, "summary": "Dentist", "start": {"dateTime": start}, "end": {"dateTime": end}, **extra}


def all_day(event_id="d1", start="2026-06-10", end="2026-06-11", **extra):
    return {"id": event_id, "summary": "Holiday", "start": {"date": start}, "end": {"date": end}, **extra}


class FakeService:
    """Behaves like ``service.events().list(...).execute()``, one page per call."""

    def __init__(self, *pages, error=None, time_zone="America/New_York"):
        self.pages = pages or ([],)
        self.error = error
        self.time_zone = time_zone
        self.calls = []

    def events(self):
        return self

    def list(self, **params):
        self.calls.append(params)
        return self

    def execute(self):
        if self.error:
            raise self.error
        number = int(self.calls[-1]["pageToken"] or 0)
        page = {"items": self.pages[number], "timeZone": self.time_zone}
        if number + 1 < len(self.pages):
            page["nextPageToken"] = str(number + 1)
        return page
