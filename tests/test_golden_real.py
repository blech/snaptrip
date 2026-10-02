"""Compare the port with the original on a real export, when one is present locally.

The original had a single home city, so this compares against a single-home
run (data/home_city.json) even if snaptrip.toml lists dated homes.
"""
import json
from datetime import date
from pathlib import Path

import pytest

from golden_compare import assert_stats_match
from snaptrip.export import load_trips
from snaptrip.stats import build_stats, trip_distances

DATA = Path(__file__).parent.parent / "data"
GOLDEN_PATH = DATA / "golden" / "real.json"

pytestmark = pytest.mark.skipif(not GOLDEN_PATH.exists(), reason="no real export golden file")


@pytest.fixture
def golden():
    return json.loads(GOLDEN_PATH.read_text())


@pytest.fixture
def real_trips(golden):
    home_city = json.loads((DATA / "home_city.json").read_text())
    today = date.fromisoformat(golden["today"])
    return trip_distances(load_trips(DATA, today=today), [(None, home_city)])


def test_distances(real_trips, golden):
    expected = {t["id"]: t for t in golden["trips"]}
    for trip in real_trips:
        assert trip["distance"] == expected[trip["id"]]["distance"], trip["id"]
        assert trip["origin"]["name"] == expected[trip["id"]]["origin"], trip["id"]


@pytest.mark.parametrize("kind", ["front", "helvetica", "detail"])
def test_stats(real_trips, golden, kind):
    assert_stats_match(build_stats(real_trips, kind), golden["stats"][kind])
