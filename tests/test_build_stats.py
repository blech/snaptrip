import copy

import pytest

from golden_compare import GOLDEN, assert_stats_match
from snaptrip.stats import build_stats


@pytest.mark.parametrize("kind", ["front", "helvetica", "detail"])
def test_matches_original(trips, kind):
    assert_stats_match(build_stats(trips, kind), GOLDEN["stats"][kind])


@pytest.mark.parametrize("year", sorted(GOLDEN["stats"]["years"]))
def test_year_matches_original(trips, year):
    assert_stats_match(build_stats(trips, "detail", int(year)), GOLDEN["stats"]["years"][year])


def test_year_holding_only_a_trip_tail_returns_none(trips):
    assert build_stats(trips, "detail", 2011) is None


def test_display_names(trips):
    countries = build_stats(trips, "detail")["countries"]
    assert countries["United Kingdom"]["inline"] == "the United Kingdom"
    assert countries["Hong Kong"]["display"] == "Hong Kong"
    assert countries["France"]["inline"] == "France"


def test_future_trips_are_counted_not_analysed(trips):
    stats = build_stats(trips, "front")
    assert stats["future"] == 1
    assert "Tokyo" not in stats["cities"]


def test_no_past_trips_does_not_crash(trips):
    future_only = [trip for trip in trips if trip["status"] == "Future"]
    for kind in ("front", "helvetica", "detail"):
        stats = build_stats(future_only, kind)
        assert stats["trips"] == 0
        assert stats["future"] == 1
        assert stats["ordered"]["countries"] == []


def test_empty_trip_list(trips):
    assert build_stats([], "detail")["trips"] == 0


def test_zero_durations_and_single_journey_do_not_divide_by_zero(trips):
    berlin = copy.deepcopy(next(t for t in trips if t["id"] == 111))
    berlin["finishdate"] = berlin["startdate"]          # zero-day trip
    berlin["outgoing_transport_type"] = "plane"         # one leg: 0.5 trips
    stats = build_stats([berlin], "detail")
    assert stats["countries"]["Germany"]["scaled"] == 0
    assert stats["types"]["plane"]["scaled"] == 0


def test_null_transport_type_is_treated_as_absent(trips):
    berlin = copy.deepcopy(next(t for t in trips if t["id"] == 111))
    berlin["outgoing_transport_type"] = None
    berlin["return_transport_type"] = None
    assert build_stats([berlin], "detail")["types"] == {}
