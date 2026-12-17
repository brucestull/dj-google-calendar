"""Everything that talks to Google. Nothing in here touches the database."""

import json
from pathlib import Path

import httplib2
from google.auth.exceptions import RefreshError, TransportError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


class GoogleCalendarError(Exception):
    """A problem reading from Google, worded for the person running the command."""


def load_credentials(token_file):
    """Read the saved login. The file is only ever read, never written."""
    path = Path(token_file)
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
        return Credentials.from_authorized_user_info(info, SCOPES)
    except FileNotFoundError:
        raise GoogleCalendarError(f"Login file not found: {path}")
    except OSError as exc:
        raise GoogleCalendarError(f"Cannot read the login file {path}: {exc.strerror}")
    except (ValueError, AttributeError):
        # Don't include the details: the file holds secrets.
        raise GoogleCalendarError(f"Not a valid login file: {path}")


def build_service(token_file):
    return build(
        "calendar", "v3", credentials=load_credentials(token_file), cache_discovery=False
    )


def fetch_events(service, calendar_id, time_min, time_max):
    """Return (events, time zone name) for a time window, reading every page.

    Repeating events come back as one item per occurrence.
    """
    events, time_zone, page_token = [], "UTC", None
    try:
        while True:
            page = (
                service.events()
                .list(
                    calendarId=calendar_id,
                    timeMin=time_min.isoformat(),
                    timeMax=time_max.isoformat(),
                    singleEvents=True,
                    orderBy="startTime",
                    maxResults=250,
                    pageToken=page_token,
                )
                .execute()
            )
            events.extend(page.get("items", []))
            time_zone = page.get("timeZone", time_zone)
            page_token = page.get("nextPageToken")
            if not page_token:
                return events, time_zone
    except RefreshError:
        raise GoogleCalendarError(
            "Google no longer accepts the saved login (it has expired or was revoked). "
            "Log in again and replace the login file."
        )
    except HttpError as exc:
        raise GoogleCalendarError(f"Google returned error {exc.status_code}: {exc.reason}")
    except (TransportError, httplib2.HttpLib2Error, OSError) as exc:
        raise GoogleCalendarError(f"Could not reach Google: {exc}")
