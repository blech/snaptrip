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


def moved_trips():
    """Fixture trips for a traveller who moved London -> San Francisco on 2008-03-01."""
    from datetime import date

    from helpers import FIXTURE_EXPORT, HOME_CITY, SAN_FRANCISCO, TODAY
    from snaptrip.export import load_trips
    from snaptrip.stats import trip_distances
    homes = [(None, HOME_CITY), (date(2008, 3, 1), SAN_FRANCISCO)]
    return by_id(trip_distances(load_trips(FIXTURE_EXPORT, today=TODAY), homes))


def test_trips_before_a_move_use_the_old_home():
    boston = moved_trips()[101]
    assert boston["origin"]["name"] == "London"
    assert boston["return"]["name"] == "London"


def test_trips_after_a_move_use_the_new_home():
    trips = moved_trips()
    assert trips[107]["origin"]["name"] == "San Francisco"   # New York
    assert trips[107]["return"]["name"] == "San Francisco"
    assert trips[105]["origin"]["name"] == "San Francisco"   # Edinburgh (Glasgow chain wins on return)
    assert trips[105]["return"]["name"] == "Glasgow"


def test_trip_starting_on_the_move_leaves_the_old_home_and_returns_to_the_new():
    hong_kong = moved_trips()[104]
    assert hong_kong["origin"]["name"] == "London"
    assert hong_kong["return"]["name"] == "San Francisco"
    assert hong_kong["distance"]["out"] != hong_kong["distance"]["return"]
