"""Shared pytest fixtures."""
import pytest

from helpers import FIXTURE_EXPORT, HOME_CITY, TODAY
from snaptrip.export import load_trips
from snaptrip.stats import trip_distances


@pytest.fixture
def trips():
    """Fixture trips with distances, freshly loaded for each test."""
    return trip_distances(load_trips(FIXTURE_EXPORT, today=TODAY), HOME_CITY)
