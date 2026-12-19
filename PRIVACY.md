# Privacy policy

dj-google-calendar is a personal, self-hosted app. It is used only by its
owner, Bruce Stull, on his own home server.

## What it accesses
- It asks Google for read-only access to Google Calendar
  (`calendar.readonly`). It cannot create, change or delete calendar events.
- It reads event titles, times, places, descriptions and links.

## What it stores
- A copy of those events, in a database on the owner's own server.
- The saved Google login, in a file on the same server that only the app's
  user can read.

## What it shares
Nothing. Calendar data is not sold, shared, sent to anyone else, or used
for advertising or training. It is used only to show the owner his own
calendar.

## Removing access and data
- Access can be removed at any time at https://myaccount.google.com/permissions
- Deleting the app's database table and login file removes all stored data.

## Use of Google user data
This app's use of information received from Google APIs follows the
[Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy),
including the Limited Use requirements.

## Contact
Questions: open an issue at https://github.com/brucestull/dj-google-calendar/issues
