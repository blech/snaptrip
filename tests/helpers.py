"""Shared constants and helpers for the test suite."""
import json
from datetime import date
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_EXPORT = FIXTURES / "export"
TODAY = date(2014, 1, 1)
HOME_CITY = json.loads((FIXTURES / "home_city.json").read_text())
SAN_FRANCISCO = {"name": "San Francisco", "country": "United States", "country_code": "US",
                 "region": "CA", "latitude": 37.7749, "longitude": -122.419, "rgb": "f4334f"}


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value)  # JSON string escapes are valid TOML
    if isinstance(value, date):
        return value.isoformat()  # a TOML local date
    return repr(value)


def write_config(directory, export_dir=FIXTURE_EXPORT, home_city=HOME_CITY,
                 flickr_user="48600109393@N01", extra="", homes=None):
    """Write a snaptrip.toml into `directory` and return its path."""
    directory = Path(directory)
    lines = [
        f"export_dir = {toml_value(str(export_dir))}",
        f"cache_dir = {toml_value(str(directory / 'cache'))}",
        f"build_dir = {toml_value(str(directory / 'build'))}",
        "",
        "[traveller]",
        'name = "Test Traveller"',
    ]
    if home_city is not None:
        lines.append("[traveller.home_city]")
        lines += [f"{key} = {toml_value(value)}" for key, value in home_city.items()]
    for home in homes or []:
        lines.append("[[traveller.homes]]")
        lines += [f"{key} = {toml_value(value)}" for key, value in home.items()]
    if flickr_user:
        lines += ["", "[flickr]", f"user = {toml_value(flickr_user)}"]
    path = directory / "snaptrip.toml"
    path.write_text("\n".join(lines) + "\n" + extra)
    return path
