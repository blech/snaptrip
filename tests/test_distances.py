import pytest

from golden_compare import GOLDEN


def by_id(trips):
    return {trip["id"]: trip for trip in trips}


@pytest.mark.parametrize("expected", GOLDEN["trips"], ids=lambda t: str(t["id"]))
def test_matches_original(trips, expected):
    trip = by_id(trips)[expected["id"]]
    assert trip["status"] == expected["status"]
    assert trip["origin"]["name"] == expected["origin"]
    assert trip["return"]["name"] == expected["return"]
    assert trip["distance"] == expected["distance"]
    assert trip.get("overlap", False) == expected["overlap"]


def test_same_day_chain(trips):
    trips = by_id(trips)
    assert trips[103]["origin"]["name"] == "Paris"
    assert trips[102]["return"]["name"] == "Lyon"


def test_next_day_chain(trips):
    trips = by_id(trips)
    assert trips[106]["origin"]["name"] == "Edinburgh"
    assert trips[105]["return"]["name"] == "Glasgow"


def test_overlapping_trip_starts_and_ends_at_outer_trip(trips):
    philadelphia = by_id(trips)[108]
    assert philadelphia["origin"]["name"] == "New York"
    assert philadelphia["return"]["name"] == "New York"
    assert philadelphia["overlap"] is True
