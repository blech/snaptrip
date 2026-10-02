import json

import pytest

from helpers import FIXTURE_EXPORT, TODAY, write_config
from snaptrip import create_app


def text(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def test_index_lists_trips_newest_first_with_links(client):
    page = text(client.get("/"))
    assert page.index("Tokyo") < page.index("Sydney") < page.index("Boston")
    assert 'href="/trip/101/"' in page
    assert "Test Traveller has been on trips in six countries" in page
    assert "spending the most time in Australia" in page
    assert 'href="/helvetica/"' in page
    assert "dopplr.csv" not in page
    assert "google-analytics" not in page and "googleapis" not in page


def test_helvetica_lists_cities_by_time_spent(client):
    page = text(client.get("/helvetica/"))
    assert "Cities for Test Traveller" in page
    assert page.index("Sydney") < page.index("Hong Kong")
    assert 'href="/trip/110/"' in page


def test_overview_has_map_years_types_and_lists(client):
    page = text(client.get("/overview/"))
    assert "<svg" in page and 'data-code="AU"' in page
    assert 'href="/overview/year/2008/"' in page
    assert 'href="/overview/year/2011/"' in page
    assert "/static/images/plane.png" in page
    assert "chart.apis.google.com" not in page
    assert "Countries visited" in page


def test_overview_fills_the_top_country(client, app):
    page = text(client.get("/overview/"))
    path = next(line for line in page.splitlines() if 'data-code="AU"' in line)
    assert 'fill="#ffffff"' not in path


def test_overview_year_page(client):
    page = text(client.get("/overview/year/2008/"))
    assert "In 2008," in page
    assert "Hong Kong" in page
    assert "Sydney" not in page.split("Cities visited")[1]


def test_year_with_only_a_trip_tail_shows_all_years(client):
    page = text(client.get("/overview/year/2011/"))
    assert "In 2011," not in page
    assert 'href="/overview/year/2013/"' in page


def test_unknown_page_is_404_with_error_page(client):
    response = client.get("/nowhere/")
    assert response.status_code == 404
    assert "There is no such page." in response.get_data(as_text=True)


@pytest.fixture
def future_only_client(tmp_path):
    data = json.loads((FIXTURE_EXPORT / "full_data.json").read_text())
    data["trips"] = [trip for trip in data["trips"] if trip["id"] == 112]
    export = tmp_path / "export"
    export.mkdir()
    (export / "full_data.json").write_text(json.dumps(data))
    return create_app(write_config(tmp_path, export_dir=export), today=TODAY).test_client()


def test_no_past_trips_renders_index_and_overview(future_only_client):
    assert "According to Dopplr, nowhere." in text(future_only_client.get("/"))
    assert "no past trips to show" in text(future_only_client.get("/overview/"))
    assert "Cities for Test Traveller" in text(future_only_client.get("/helvetica/"))
