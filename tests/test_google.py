import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from django.test import SimpleTestCase
from google.auth.exceptions import RefreshError, TransportError
from googleapiclient.errors import HttpError
from httplib2 import Response, ServerNotFoundError

from dj_google_calendar.google import GoogleCalendarError, build_service, fetch_events, load_credentials

from .fakes import FakeService

LOGIN = {"client_id": "id", "client_secret": "hush", "refresh_token": "r"}
DAY = datetime(2026, 6, 1, tzinfo=timezone.utc)


class LoginFileTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "token.json"

    def test_good_file_gives_a_read_only_service(self):
        self.path.write_text(json.dumps(LOGIN))
        self.assertEqual(
            load_credentials(self.path).scopes, ["https://www.googleapis.com/auth/calendar.readonly"]
        )
        self.assertTrue(hasattr(build_service(self.path), "events"))

    def test_bad_files(self):
        for text in ("not json", "[]", json.dumps({"client_secret": "hush"})):
            with self.subTest(text=text):
                self.path.write_text(text)
                with self.assertRaisesMessage(GoogleCalendarError, "Not a valid login file") as caught:
                    load_credentials(self.path)
                self.assertNotIn("hush", str(caught.exception))

    def test_missing_and_unreadable(self):
        with self.assertRaisesMessage(GoogleCalendarError, "Login file not found"):
            load_credentials(self.path)
        with self.assertRaisesMessage(GoogleCalendarError, "Cannot read the login file"):
            load_credentials(self.path.parent)  # a folder


class GoogleErrorTests(SimpleTestCase):
    def test_errors_become_clear_messages(self):
        not_found = HttpError(Response({"status": 404}), b'{"error": {"message": "Not Found"}}')
        for error, message in [
            (RefreshError("invalid_grant"), "Log in again"),
            (not_found, "Google returned error 404: Not Found"),
            (ServerNotFoundError("no DNS"), "Could not reach Google: no DNS"),
            (TransportError("offline"), "Could not reach Google: offline"),
            (TimeoutError("timed out"), "Could not reach Google: timed out"),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesMessage(GoogleCalendarError, message):
                    fetch_events(FakeService(error=error), "primary", DAY, DAY)
