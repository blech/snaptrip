"""Load the golden output and normalise port output to the same shape."""
import json
from datetime import date
from pathlib import Path

GOLDEN = json.loads((Path(__file__).parent / "golden" / "fixture.json").read_text())


def normalise(obj):
    """Match the harness: string keys, ISO dates, trip dicts replaced by their id."""
    def walk(value):
        if isinstance(value, dict):
            if {"id", "start", "city"} <= value.keys():
                return {"trip": value["id"]}
            return {str(k): walk(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [walk(v) for v in value]
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        return value
    return json.loads(json.dumps(walk(obj)))


# ordered list name -> (table, field, transform) used to compare orderings.
# The original sorted Python 2 dicts, whose iteration order is arbitrary, so
# items with equal sort keys may legitimately come out in a different order.
ORDERINGS = {
    "types": ("types", "trips", int),
    "years_by_trip": ("years", "trips", None),
    "years_by_days": ("years", "duration", None),
    "years_by_dist": ("years", "distance", None),
    "countries": ("countries", "duration", None),
    "cities": ("cities", "duration", None),
}


def assert_stats_match(actual, expected):
    if expected is None:
        assert actual is None
        return
    actual = normalise(actual)
    expected = dict(expected)
    actual_ordered = actual.pop("ordered")
    expected_ordered = expected.pop("ordered")
    assert actual == expected
    assert actual_ordered["years"] == expected_ordered["years"]
    for name, (table, field, transform) in ORDERINGS.items():
        if name not in expected_ordered:
            assert name not in actual_ordered
            continue
        assert sorted(map(str, actual_ordered[name])) == sorted(map(str, expected_ordered[name]))

        def keys(names, source):
            values = [source[table][str(n)][field] for n in names]
            return [transform(v) for v in values] if transform else values

        assert keys(actual_ordered[name], actual) == keys(expected_ordered[name], expected)
