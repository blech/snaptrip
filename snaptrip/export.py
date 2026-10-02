"""Load trips from a Dopplr data export directory."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

NO_NOTES = re.compile(r"(\n\n)?No notes so far\.\s*$")


class ExportError(Exception):
    pass


def trip_status(start, finish, today):
    """Past, Ongoing or Future, with the original's boundaries."""
    if start <= today:
        return "Ongoing" if finish > today else "Past"
    return "Future"


def parse_ics(text):
    """Return each VEVENT as a dict of property name to raw value."""
    text = re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n"))
    events, current = [], None
    for line in text.split("\n"):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            events.append(current)
            current = None
        elif current is not None and ":" in line:
            name, value = line.split(":", 1)
            current[name.split(";")[0]] = value
    return events


def _unescape(value):
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def _attach_notes(trips, events):
    for trip in trips:
        start = trip["startdate"].strftime("%Y%m%d")
        end = (trip["finishdate"] + timedelta(days=1)).strftime("%Y%m%d")  # DTEND is exclusive
        for event in events:
            if (event.get("DTSTART") == start and event.get("DTEND") == end
                    and _unescape(event.get("LOCATION", "")).startswith(trip["city"]["name"])):
                notes = NO_NOTES.sub("", _unescape(event.get("DESCRIPTION", ""))).strip()
                trip["notes"] = notes or None
                break


def load_trips(export_dir, today=None):
    export_dir = Path(export_dir)
    path = export_dir / "full_data.json"
    if not path.exists():
        raise ExportError(f"{path} not found; is export_dir pointing at a Dopplr export?")
    today = today or date.today()
    trips = [dict(trip) for trip in json.loads(path.read_text(encoding="utf-8")).get("trips", [])]
    for trip in trips:
        trip["startdate"] = date.fromisoformat(trip["start"])
        trip["finishdate"] = date.fromisoformat(trip["finish"])
        match = re.search(r"/trip/([^/]+)/", trip.get("url", ""))
        trip["nick"] = match.group(1) if match else None
        trip["status"] = trip_status(trip["startdate"], trip["finishdate"], today)
        trip["notes"] = None
    trips.sort(key=lambda t: (t["startdate"], t["finishdate"], t["id"]))
    ics = export_dir / "trips.ics"
    if ics.exists():
        _attach_notes(trips, parse_ics(ics.read_text(encoding="utf-8")))
    return trips
