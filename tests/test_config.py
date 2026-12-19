import pytest

from helpers import HOME_CITY, write_config
from snaptrip.config import (DEFAULT_ATTRIBUTION, DEFAULT_TILE_URL,
                             ConfigError, load_config)


def test_loads_traveller_home_city_and_flickr_user(tmp_path):
    config = load_config(write_config(tmp_path))
    assert config.traveller_name == "Test Traveller"
    assert config.nick is None
    assert config.homes[0][1]["name"] == "London"
    assert config.homes[0][1]["latitude"] == HOME_CITY["latitude"]
    assert config.flickr_user == "48600109393@N01"


def test_map_defaults(tmp_path):
    config = load_config(write_config(tmp_path))
    assert config.tile_url == DEFAULT_TILE_URL
    assert config.attribution == DEFAULT_ATTRIBUTION


def test_map_settings_override_defaults(tmp_path):
    extra = '[map]\ntile_url = "https://tiles.example/{z}/{x}/{y}.png"\nattribution = "Example"\n'
    config = load_config(write_config(tmp_path, extra=extra))
    assert config.tile_url == "https://tiles.example/{z}/{x}/{y}.png"
    assert config.attribution == "Example"


def test_relative_paths_resolve_against_config_directory(tmp_path):
    path = tmp_path / "snaptrip.toml"
    path.write_text(
        '[traveller]\nname = "T"\n[traveller.home_city]\n'
        'name = "London"\ncountry = "United Kingdom"\ncountry_code = "GB"\n'
        "latitude = 51.5\nlongitude = -0.1\n"
    )
    config = load_config(path)
    assert config.export_dir == (tmp_path / "data").resolve()
    assert config.cache_dir == (tmp_path / "cache").resolve()
    assert config.build_dir == (tmp_path / "build").resolve()
    assert config.homes[0][1]["rgb"] == "cccccc"
    assert config.flickr_user is None


def test_urls_are_relative_unless_turned_off(tmp_path):
    path = write_config(tmp_path)
    assert load_config(path).relative_urls is True
    path.write_text("relative_urls = false\n" + path.read_text())
    assert load_config(path).relative_urls is False


def test_relative_urls_must_be_a_boolean(tmp_path):
    path = write_config(tmp_path)
    path.write_text('relative_urls = "false"\n' + path.read_text())
    with pytest.raises(ConfigError, match="relative_urls must be true or false"):
        load_config(path)


def test_missing_file_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="snaptrip.example.toml"):
        load_config(tmp_path / "snaptrip.toml")


def test_missing_home_city_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="home_city is required"):
        load_config(write_config(tmp_path, home_city=None))


def test_incomplete_home_city_names_missing_fields(tmp_path):
    with pytest.raises(ConfigError, match="latitude, longitude"):
        load_config(write_config(tmp_path, home_city={
            "name": "London", "country": "United Kingdom", "country_code": "GB"}))


@pytest.mark.parametrize("build_dir", [".", "..", "export", "cache"])
def test_build_dir_must_not_contain_source_export_or_cache(tmp_path, build_dir):
    (tmp_path / "export").mkdir()
    path = write_config(tmp_path, export_dir=tmp_path / "export")
    text = path.read_text().replace(
        f'build_dir = "{tmp_path / "build"}"', f'build_dir = "{build_dir}"')
    path.write_text(text)
    with pytest.raises(ConfigError, match="build_dir"):
        load_config(path)


def test_build_dir_inside_project_is_fine(tmp_path):
    path = write_config(tmp_path)
    assert load_config(path).build_dir == (tmp_path / "build").resolve()


def test_single_home_city_becomes_one_home_with_no_start_date(tmp_path):
    config = load_config(write_config(tmp_path))
    assert config.homes == [(None, {**HOME_CITY})]


def test_dated_homes_are_parsed_in_order(tmp_path):
    from datetime import date

    from helpers import SAN_FRANCISCO
    config = load_config(write_config(tmp_path, home_city=None, homes=[
        HOME_CITY, {"from": date(2010, 9, 22), **SAN_FRANCISCO}]))
    assert config.homes == [(None, HOME_CITY), (date(2010, 9, 22), SAN_FRANCISCO)]


def test_home_city_and_homes_together_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="not both"):
        load_config(write_config(tmp_path, homes=[HOME_CITY]))


@pytest.mark.parametrize("homes, message", [
    ("none", "home_city is required"),
    ("second-without-from", "needs a 'from' date"),
    ("out-of-order", "in date order"),
    ("missing-fields", r"traveller.homes\[2\] is missing: latitude, longitude"),
])
def test_invalid_homes(tmp_path, homes, message):
    from datetime import date

    from helpers import SAN_FRANCISCO
    sf = {"from": date(2010, 9, 22), **SAN_FRANCISCO}
    cases = {
        "none": [],
        "second-without-from": [HOME_CITY, SAN_FRANCISCO],
        "out-of-order": [HOME_CITY, sf, {**HOME_CITY, "from": date(2009, 1, 1)}],
        "missing-fields": [HOME_CITY, {"from": date(2010, 9, 22), "name": "San Francisco",
                                       "country": "United States", "country_code": "US"}],
    }
    homes = cases[homes]
    with pytest.raises(ConfigError, match=message):
        load_config(write_config(tmp_path, home_city=None, homes=homes))
