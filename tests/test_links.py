import copy

import pytest

from golden_compare import GOLDEN, normalise
from snaptrip.stats import links_for_trip

LATER_TRIPS = [trip_id for trip_id in GOLDEN["links"] if trip_id != "101"]


@pytest.mark.parametrize("trip_id", LATER_TRIPS)
def test_matches_original(trips, trip_id):
    actual = normalise(links_for_trip(trips, int(trip_id)))
    expected = GOLDEN["links"][trip_id]
    assert actual.get("prev") == expected.get("prev")
    assert actual.get("next") == expected.get("next")
    assert actual["city_ids"] == expected["city_ids"]
    for key in ("city_prev", "city_next"):
        assert (actual.get(key) or {}).get("id") == (expected.get(key) or {}).get("id")


def test_first_trip_gets_links(trips):
    assert GOLDEN["links"]["101"] == {}  # the original's bug
    links = links_for_trip(trips, 101)
    assert "prev" not in links
    assert links["next"] == {"id": 102, "status": "Past", "city": "Paris"}
    assert links["city_ids"] == [101]


def test_last_trip_has_no_next(trips):
    links = links_for_trip(trips, 112)
    assert links["prev"]["id"] == 111
    assert "next" not in links


def test_city_links_carry_their_own_status(trips):
    paris, lyon, paris_again = (copy.deepcopy(t) for t in trips if t["id"] in (102, 103, 109))
    paris_again["status"] = "Future"
    links = links_for_trip([paris, lyon, paris_again], 102)
    assert links["city_next"] == {"id": 109, "status": "Future"}
    assert links["city_ids"] == [102, 109]


def test_unknown_trip(trips):
    assert links_for_trip(trips, 999) == {}
