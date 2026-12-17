# dj-google-calendar

A small reusable Django app that keeps a **read-only copy** of a Google Calendar
in your database and shows it in the Django admin.

- One way only: Google to Django. It never changes your calendar.
- Copies new and changed events, and removes ones you deleted in Google.
- Each occurrence of a repeating event is its own row.

## Install

    uv add "git+https://github.com/brucestull/dj-google-calendar.git@v0.1.0"

Then in `settings.py`:

    INSTALLED_APPS += ["dj_google_calendar"]
    DJ_GOOGLE_CALENDAR_TOKEN_FILE = "/path/to/token.json"
    # DJ_GOOGLE_CALENDAR_ID = "primary"   # optional, this is the default

And create the table:

    python manage.py migrate

## The login file

`token.json` is a saved Google login (an "authorized user" file) with the
`calendar.readonly` permission, made with an OAuth client of type **Desktop app**.
`google-auth-oauthlib` creates one with `credentials.to_json()`.

It gives access to your calendar, so keep it out of git and readable only by the
user that runs Django. This app reads the file and never writes to it.

If your Google Cloud project is in "Testing" status, Google expires the login
after 7 days. The command then tells you to log in again.

## Sync

    python manage.py sync_google_calendar
    python manage.py sync_google_calendar --dry-run
    python manage.py sync_google_calendar --days-back 0 --days-ahead 90

The default window is 7 days back to 30 days ahead. Events outside the window
are left as they were. If Google can't be read, nothing is changed.

## Good to know

- Event titles, places and notes are stored as plain text in your database.
  Any staff user with permission to view calendar events can read them.
- This version copies one calendar, with one login for the whole site.
- The admin shows times in the calendar's own time zone.

## Tests

    uv run coverage run -m django test --settings=tests.settings
    uv run coverage report

The tests use a stand-in for Google, so they need no login or network.
