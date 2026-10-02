"""Shared pytest fixtures."""
import pytest

from helpers import FIXTURE_EXPORT, HOME_CITY, TODAY, write_config
from snaptrip import create_app
from snaptrip.export import load_trips
from snaptrip.stats import trip_distances


@pytest.fixture
def trips():
    """Fixture trips with distances, freshly loaded for each test."""
    return trip_distances(load_trips(FIXTURE_EXPORT, today=TODAY), [(None, HOME_CITY)])


@pytest.fixture
def app(tmp_path):
    return create_app(write_config(tmp_path), today=TODAY)


@pytest.fixture
def client(app):
    return app.test_client()
