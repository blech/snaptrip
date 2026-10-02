import json
import shutil
from datetime import date

import pytest

from helpers import FIXTURE_EXPORT, TODAY
from snaptrip.export import ExportError, load_trips, parse_ics, trip_status


def by_id(trips):
    return {trip["id"]: trip for trip in trips}


def test_loads_all_trips_sorted_by_date():
    trips = load_trips(FIXTURE_EXPORT, today=TODAY)
    assert [t["id"] for t in trips] == list(range(101, 113))


def test_sorts_trips_that_arrive_out_of_order(tmp_path):
    data = json.loads((FIXTURE_EXPORT / "full_data.json").read_text())
    data["trips"].reverse()
    (tmp_path / "full_data.json").write_text(json.dumps(data))
    trips = load_trips(tmp_path, today=TODAY)
    assert [t["id"] for t in trips] == list(range(101, 113))


def test_parses_dates_and_nick():
    boston = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))[101]
    assert boston["startdate"] == date(2007, 8, 28)
    assert boston["finishdate"] == date(2007, 9, 3)
    assert boston["nick"] == "tester"


def test_status_relative_to_today():
    trips = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))
    assert trips[111]["status"] == "Past"
    assert trips[112]["status"] == "Future"


@pytest.mark.parametrize("today, expected", [
    (date(2008, 2, 29), "Future"),
    (date(2008, 3, 1), "Ongoing"),
    (date(2008, 3, 8), "Ongoing"),
    (date(2008, 3, 9), "Past"),
])
def test_trip_status_boundaries(today, expected):
    # Matches the original: start <= today is under way; finish > today is ongoing.
    assert trip_status(date(2008, 3, 1), date(2008, 3, 9), today) == expected


def test_notes_from_ics():
    trips = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))
    assert trips[101]["notes"] == "Mostly in New Hampshire, but I flew in and out of Boston."
    assert trips[104]["notes"] == "Conference week.\n\nDim sum every day."
    assert trips[107]["notes"] is None   # only "No notes so far."
    assert trips[102]["notes"] is None   # no matching event


def test_missing_ics_means_no_notes(tmp_path):
    shutil.copy(FIXTURE_EXPORT / "full_data.json", tmp_path / "full_data.json")
    trips = load_trips(tmp_path, today=TODAY)
    assert all(trip["notes"] is None for trip in trips)


def test_missing_full_data_is_an_export_error(tmp_path):
    with pytest.raises(ExportError, match="full_data.json"):
        load_trips(tmp_path, today=TODAY)


def test_parse_ics_unfolds_and_strips_parameters():
    events = parse_ics("BEGIN:VEVENT\nDTSTART;VALUE=DATE:20070828\nSUMMARY:in Bos\n ton\nEND:VEVENT\n")
    assert events == [{"DTSTART": "20070828", "SUMMARY": "in Boston"}]
