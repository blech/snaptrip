# Static snaptrip Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Revive snaptrip as a Flask app that renders a Dopplr export plus public Flickr photos, and freezes to a static site.

**Architecture:** A `snaptrip` package with Flask-free modules (`config`, `export`, `colours`, `stats`, `flickr`, `worldmap`) and a thin Flask layer (`views`, `cli`) built by `create_app()`. Stats logic is ported from the 2008 `main.py` and checked against golden output produced by running the original code under Python 2.7 in Docker. Frozen-Flask writes the static site with relative URLs.

**Tech Stack:** Python ≥ 3.11, Flask 3, Frozen-Flask, geopy, requests, pytest, uv. Vendored front-end: jQuery 3.7.1, Leaflet 1.9.4. Natural Earth 1:110m countries (public domain).

**Spec:** `docs/superpowers/specs/2026-10-02-static-snaptrip-design.md`

## Global Constraints

- Python `>=3.11` (uses `tomllib`). Dependencies: `flask>=3.0`, `frozen-flask>=1.0.2`, `geopy>=2.4`, `requests>=2.31`; dev: `pytest>=8`. No other runtime dependencies.
- Run everything through uv: `uv run pytest`, `uv run flask --app snaptrip …`.
- `data/`, `cache/`, `build/` and `snaptrip.toml` are never committed. The Flickr API key comes only from the `FLICKR_API_KEY` environment variable and never appears in any file.
- Tests never touch the network. Flickr HTTP is injected; tests pass fakes.
- Every route URL ends in `/`. Templates build every internal URL with `url_for` (Frozen-Flask makes them relative at freeze time). No hard-coded `/…` paths in templates.
- Templates are Jinja2 only. Page text uses the original third-person wording ("Test Traveller has been…", "Their next trip…").
- Faithful look: keep `core.css`, the existing images, the existing markup structure and classes. Replace only what is broken or removed.
- The original code for golden output is git revision `dd630f6` (`main.py` and `colors/`).
- Tests use the fixed date `2014-01-01` as "today".
- Commit steps show only the subject line. Every commit message must end with this trailer block (separated from the subject by a blank line):
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01EU3jMJfCu3iAYkj8kN8Sx9
  ```

## Review Focus

1. Flickr photo titles and city names containing `'`, `"`, `<` or `&` must be escaped in HTML attributes and must not break inline JavaScript. Test in Task 11.
2. An export with no past trips (all trips in the future) must render the index and overview pages without an `IndexError`. Tests in Task 5 and Task 10.
3. A year that only holds the tail of a trip spanning New Year (2011 in the fixture) is linked from the overview. The frozen site must contain that page and all its links must resolve. Tests in Task 10 and Task 12.
4. A Flickr search with zero results (`"pages": 0`) and one with several pages must both terminate and collect every photo. Tests in Task 7.
5. The frozen site must work under a sub-path (for example a GitHub Pages project site), so no frozen `href`/`src` may start with `/`. Test in Task 12.

## Deliberate refinements of the spec

Planning against the original code showed these were better choices. Don't revert them.

- **Colours:** ported verbatim from NodeBox's formulas rather than via `colorsys`, which rounds differently in the last bit.
- **Distances:** the golden harness uses geopy 1.23, whose default is geodesic, so distances are compared exactly instead of to ±1 km.
- **Flickr extras:** `date_taken,geo,url_sq`. 75 px squares match the original layout. Tags aren't needed because "tagged" means "found by the machine-tag search".
- **Empty years:** a year page with no starting trips renders the all-years overview instead of redirecting. A redirect would break relative links when frozen.
- **Wording:** page text uses the original's third-person ("viewing someone else's trips") wording, because visitors to a public site aren't the traveller.
- **Trip notes:** shown on the trip page under the heading.
- **Same-city links:** previous/next trip to the same city, commented out in the original template, are shown now that they're correct.
- **Test fixtures:** Flickr test responses are built inline in the tests rather than stored under `tests/fixtures/flickr/`.
- **Map line:** the trip map draws the origin→destination line the spec describes. The original had this line commented out.

## File Structure

```
pyproject.toml                    project metadata, deps, pytest config
snaptrip.example.toml             demo config pointing at the fixture export
README.md                         usage
snaptrip/
  __init__.py                     create_app()
  config.py                       Config dataclass, load_config(), ConfigError
  export.py                       load_trips(), parse_ics(), trip_status(), ExportError
  colours.py                      NodeBox colour operations used by build_stats
  stats.py                        trip_distances(), build_stats(), links_for_trip(), NUMBERS
  flickr.py                       fetch (search, cache) and merge (photos_for_trip)
  worldmap.py                     render_svg()
  views.py                        routes and error handler
  cli.py                          fetch-photos, freeze, make_freezer()
  data/countries-110m.json        simplified Natural Earth outlines
  templates/                      index, helvetica, overview, trip, error, includes/header
  static/style/, static/images/   moved from repo root
  static/vendor/                  jquery-3.7.1.min.js, leaflet/
tools/prepare_countries.py        regenerates data/countries-110m.json
tests/
  conftest.py                     shared fixtures
  helpers.py                      constants and write_config()
  golden_compare.py               normalise() and comparison helpers
  fixtures/home_city.json
  fixtures/export/full_data.json, trips.ics
  golden/harness.py, README.md, fixture.json
  test_*.py
```

---

### Task 1: Project scaffold and config

**Files:**
- Delete: `main.py`, `app.yaml`, `index.yaml`, `feedparser.py`, `appengine_utilities/`, `colors/`, `flickrapi/`, `icalendar/`, `jinja2/`, `pytz/`, `geopy` (submodule), `.gitmodules`, `static/js/`, `static/images/google_map_overlay.png`, `templates/sets.html`, `templates/set.html`, `templates/overview.csv`, `templates/form.html`, `templates/login.html`, `templates/includes/header-beta.html`, `templates/includes/footer.html`
- Move: `templates/` → `snaptrip/templates/`, `static/` → `snaptrip/static/`
- Create: `pyproject.toml`, `snaptrip/__init__.py`, `snaptrip/config.py`, `tests/helpers.py`, `tests/conftest.py`, `tests/fixtures/home_city.json`, `tests/test_config.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `snaptrip.config.Config` (frozen dataclass with fields `export_dir: Path`, `cache_dir: Path`, `build_dir: Path`, `traveller_name: str`, `nick: str | None`, `home_city: dict`, `flickr_user: str | None`, `tile_url: str`, `attribution: str`), `load_config(path) -> Config`, `ConfigError(Exception)`, `DEFAULT_TILE_URL`, `DEFAULT_ATTRIBUTION`. Test helpers `tests/helpers.py`: `FIXTURES`, `FIXTURE_EXPORT`, `TODAY`, `HOME_CITY`, `write_config(directory, export_dir=FIXTURE_EXPORT, home_city=HOME_CITY, flickr_user="48600109393@N01", extra="") -> Path`.

- [ ] **Step 1: Remove the App Engine code and vendored libraries**

```bash
git rm -q -r main.py app.yaml index.yaml feedparser.py appengine_utilities colors flickrapi icalendar jinja2 pytz static/js static/images/google_map_overlay.png
git rm -q geopy
git rm -q .gitmodules 2>/dev/null || true
rm -rf .git/modules/geopy
git rm -q templates/sets.html templates/set.html templates/overview.csv templates/form.html templates/login.html templates/includes/header-beta.html templates/includes/footer.html
mkdir -p snaptrip
git mv templates snaptrip/templates
git mv static snaptrip/static
git status --short | head -30
```

Expected: deletions plus renames `templates/… -> snaptrip/templates/…` and `static/… -> snaptrip/static/…`.

- [ ] **Step 2: Extend `.gitignore`**

Replace `.gitignore` with:

```
.DS_Store
*.pyc
__pycache__/
*.egg-info/
.venv/
.pytest_cache/
data/
cache/
build/
snaptrip.toml
tests/golden/original/
```

- [ ] **Step 3: Create `pyproject.toml`**

```toml
[project]
name = "snaptrip"
version = "2.0.0"
description = "A static site of Dopplr trips and the Flickr photos taken on them"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "flask>=3.0",
    "frozen-flask>=1.0.2",
    "geopy>=2.4",
    "requests>=2.31",
]

[dependency-groups]
dev = ["pytest>=8"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["snaptrip"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

Create `snaptrip/__init__.py` containing only:

```python
"""snaptrip: a static site of Dopplr trips and the Flickr photos taken on them."""
```

Run: `uv sync`
Expected: creates `.venv` and `uv.lock`, installs Flask, Frozen-Flask, geopy, requests, pytest.

- [ ] **Step 4: Create test helpers and the fixture home city**

`tests/fixtures/home_city.json`:

```json
{
  "name": "London",
  "country": "United Kingdom",
  "country_code": "GB",
  "woeid": "44418",
  "latitude": 51.5084,
  "longitude": -0.125533,
  "rgb": "59ead8"
}
```

`tests/helpers.py`:

```python
"""Shared constants and helpers for the test suite."""
import json
from datetime import date
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_EXPORT = FIXTURES / "export"
TODAY = date(2014, 1, 1)
HOME_CITY = json.loads((FIXTURES / "home_city.json").read_text())


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value)  # JSON string escapes are valid TOML
    return repr(value)


def write_config(directory, export_dir=FIXTURE_EXPORT, home_city=HOME_CITY,
                 flickr_user="48600109393@N01", extra=""):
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
    if flickr_user:
        lines += ["", "[flickr]", f"user = {toml_value(flickr_user)}"]
    path = directory / "snaptrip.toml"
    path.write_text("\n".join(lines) + "\n" + extra)
    return path
```

`tests/conftest.py`:

```python
"""Shared pytest fixtures."""
```

- [ ] **Step 5: Write the failing config tests**

`tests/test_config.py`:

```python
import pytest

from helpers import HOME_CITY, write_config
from snaptrip.config import (DEFAULT_ATTRIBUTION, DEFAULT_TILE_URL,
                             ConfigError, load_config)


def test_loads_traveller_home_city_and_flickr_user(tmp_path):
    config = load_config(write_config(tmp_path))
    assert config.traveller_name == "Test Traveller"
    assert config.nick is None
    assert config.home_city["name"] == "London"
    assert config.home_city["latitude"] == HOME_CITY["latitude"]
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
    assert config.home_city["rgb"] == "cccccc"
    assert config.flickr_user is None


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
```

- [ ] **Step 6: Run the tests to verify they fail**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snaptrip.config'`.

- [ ] **Step 7: Implement `snaptrip/config.py`**

```python
"""Load and validate snaptrip.toml."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
HOME_CITY_FIELDS = ("name", "country", "country_code", "latitude", "longitude")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    export_dir: Path
    cache_dir: Path
    build_dir: Path
    traveller_name: str
    nick: str | None
    home_city: dict
    flickr_user: str | None
    tile_url: str
    attribution: str


def load_config(path):
    path = Path(path)
    if not path.exists():
        raise ConfigError(
            f"{path} not found; copy snaptrip.example.toml to snaptrip.toml and edit it")
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    base = path.resolve().parent

    def directory(key, default):
        return (base / raw.get(key, default)).resolve()

    traveller = raw.get("traveller") or {}
    name = traveller.get("name")
    if not name:
        raise ConfigError("traveller.name is required")
    home_city = traveller.get("home_city")
    if not home_city:
        raise ConfigError(
            "traveller.home_city is required: the export has no home city, "
            "and trip distances depend on it")
    missing = [field for field in HOME_CITY_FIELDS if field not in home_city]
    if missing:
        raise ConfigError(f"traveller.home_city is missing: {', '.join(missing)}")

    flickr = raw.get("flickr") or {}
    map_settings = raw.get("map") or {}
    return Config(
        export_dir=directory("export_dir", "data"),
        cache_dir=directory("cache_dir", "cache"),
        build_dir=directory("build_dir", "build"),
        traveller_name=name,
        nick=traveller.get("nick"),
        home_city={"rgb": "cccccc", **home_city},
        flickr_user=flickr.get("user"),
        tile_url=map_settings.get("tile_url", DEFAULT_TILE_URL),
        attribution=map_settings.get("attribution", DEFAULT_ATTRIBUTION),
    )
```

- [ ] **Step 8: Run the tests to verify they pass**

Run: `uv run pytest tests/test_config.py -v`
Expected: 7 passed.

- [ ] **Step 9: Commit**

```bash
git add -A
git commit -m "Replace App Engine app with snaptrip package scaffold and config loader"
```

---

### Task 2: Fixture export and export loader

**Files:**
- Create: `tests/fixtures/export/full_data.json`, `tests/fixtures/export/trips.ics`, `snaptrip/export.py`, `tests/test_export.py`

**Interfaces:**
- Consumes: `tests/helpers.py` (`FIXTURE_EXPORT`, `TODAY`).
- Produces: `snaptrip.export.load_trips(export_dir, today=None) -> list[dict]`. Each trip is the export dict plus `startdate: date`, `finishdate: date`, `nick: str | None`, `status: "Past" | "Ongoing" | "Future"`, `notes: str | None`; sorted by `(startdate, finishdate, id)`. Also `trip_status(start, finish, today) -> str`, `parse_ics(text) -> list[dict]`, `ExportError(Exception)`.

The fixture is the shared test bed for every later task. Its trips are chosen to hit edge cases:

| id | city | dates | why |
|---|---|---|---|
| 101 | Boston | 2007-08-28 → 09-03 | ICS notes, folded ICS line |
| 102 | Paris | 2007-11-10 → 11-14 | |
| 103 | Lyon | 2007-11-14 → 11-16 | same-day chain from 102 |
| 104 | Hong Kong | 2008-03-01 → 03-09 | "Hong Kong" display rule; ICS notes with two parts |
| 105 | Edinburgh | 2008-06-05 → 06-08 | "United …" country |
| 106 | Glasgow | 2008-06-09 → 06-10 | next-day chain from 105 |
| 107 | New York | 2008-12-28 → 2009-01-04 | spans New Year; ICS "No notes so far." only |
| 108 | Philadelphia | 2009-01-02 → 01-03 | overlaps inside 107 |
| 109 | Paris | 2009-05-01 → 05-03 | second Paris trip (city links) |
| 110 | Sydney | 2010-12-20 → 2011-01-05 | 2011 holds only this trip's tail; top country |
| 111 | Berlin | 2013-09-20 → 09-23 | no transport types |
| 112 | Tokyo | 2014-03-01 → 03-10 | future relative to 2014-01-01 |

- [ ] **Step 1: Create `tests/fixtures/export/full_data.json`**

```json
{
  "places": [],
  "beentheres": [],
  "questions": [],
  "answers": [],
  "trips": [
    {"id": 101, "url": "http://www.dopplr.com/trip/tester/101", "start": "2007-08-28", "finish": "2007-09-03", "outgoing_transport_type": "plane", "return_transport_type": "plane", "tag": [],
     "city": {"name": "Boston", "country": "United States", "country_code": "US", "region": "MA", "woeid": "2367105", "geoname_id": 4930956, "latitude": 42.3584, "longitude": -71.0598, "rgb": "cb7258", "url": "http://www.dopplr.com/place/us/ma/boston"}},
    {"id": 102, "url": "http://www.dopplr.com/trip/tester/102", "start": "2007-11-10", "finish": "2007-11-14", "outgoing_transport_type": "train", "return_transport_type": "train", "tag": [],
     "city": {"name": "Paris", "country": "France", "country_code": "FR", "woeid": "615702", "geoname_id": 2988507, "latitude": 48.8534, "longitude": 2.3488, "rgb": "4a7bd0", "url": "http://www.dopplr.com/place/fr/paris"}},
    {"id": 103, "url": "http://www.dopplr.com/trip/tester/103", "start": "2007-11-14", "finish": "2007-11-16", "outgoing_transport_type": "train", "return_transport_type": "train", "tag": [],
     "city": {"name": "Lyon", "country": "France", "country_code": "FR", "woeid": "609125", "geoname_id": 2996944, "latitude": 45.7485, "longitude": 4.8467, "rgb": "e0a030", "url": "http://www.dopplr.com/place/fr/lyon"}},
    {"id": 104, "url": "http://www.dopplr.com/trip/tester/104", "start": "2008-03-01", "finish": "2008-03-09", "outgoing_transport_type": "plane", "return_transport_type": "plane", "tag": [],
     "city": {"name": "Hong Kong", "country": "Hong Kong", "country_code": "HK", "woeid": "2165352", "geoname_id": 1819729, "latitude": 22.2855, "longitude": 114.158, "rgb": "d04a8c", "url": "http://www.dopplr.com/place/hk/hong-kong"}},
    {"id": 105, "url": "http://www.dopplr.com/trip/tester/105", "start": "2008-06-05", "finish": "2008-06-08", "outgoing_transport_type": "train", "return_transport_type": "car", "tag": [],
     "city": {"name": "Edinburgh", "country": "United Kingdom", "country_code": "GB", "woeid": "19344", "geoname_id": 2650225, "latitude": 55.9502, "longitude": -3.1875, "rgb": "6c4ad0", "url": "http://www.dopplr.com/place/gb/edinburgh"}},
    {"id": 106, "url": "http://www.dopplr.com/trip/tester/106", "start": "2008-06-09", "finish": "2008-06-10", "outgoing_transport_type": "car", "return_transport_type": "train", "tag": [],
     "city": {"name": "Glasgow", "country": "United Kingdom", "country_code": "GB", "woeid": "21125", "geoname_id": 2648579, "latitude": 55.8651, "longitude": -4.2576, "rgb": "4ad08c", "url": "http://www.dopplr.com/place/gb/glasgow"}},
    {"id": 107, "url": "http://www.dopplr.com/trip/tester/107", "start": "2008-12-28", "finish": "2009-01-04", "outgoing_transport_type": "plane", "return_transport_type": "plane", "tag": [],
     "city": {"name": "New York", "country": "United States", "country_code": "US", "region": "NY", "woeid": "2459115", "geoname_id": 5128581, "latitude": 40.7143, "longitude": -74.006, "rgb": "f4334f", "url": "http://www.dopplr.com/place/us/ny/new-york"}},
    {"id": 108, "url": "http://www.dopplr.com/trip/tester/108", "start": "2009-01-02", "finish": "2009-01-03", "outgoing_transport_type": "train", "return_transport_type": "train", "tag": [],
     "city": {"name": "Philadelphia", "country": "United States", "country_code": "US", "region": "PA", "woeid": "2471217", "geoname_id": 4560349, "latitude": 39.9523, "longitude": -75.1638, "rgb": "8cd04a", "url": "http://www.dopplr.com/place/us/pa/philadelphia"}},
    {"id": 109, "url": "http://www.dopplr.com/trip/tester/109", "start": "2009-05-01", "finish": "2009-05-03", "outgoing_transport_type": "ferry", "return_transport_type": "ferry", "tag": [],
     "city": {"name": "Paris", "country": "France", "country_code": "FR", "woeid": "615702", "geoname_id": 2988507, "latitude": 48.8534, "longitude": 2.3488, "rgb": "4a7bd0", "url": "http://www.dopplr.com/place/fr/paris"}},
    {"id": 110, "url": "http://www.dopplr.com/trip/tester/110", "start": "2010-12-20", "finish": "2011-01-05", "outgoing_transport_type": "plane", "return_transport_type": "plane", "tag": [],
     "city": {"name": "Sydney", "country": "Australia", "country_code": "AU", "region": "NSW", "woeid": "1105779", "geoname_id": 2147714, "latitude": -33.8679, "longitude": 151.207, "rgb": "30a0e0", "url": "http://www.dopplr.com/place/au/nsw/sydney"}},
    {"id": 111, "url": "http://www.dopplr.com/trip/tester/111", "start": "2013-09-20", "finish": "2013-09-23", "tag": [],
     "city": {"name": "Berlin", "country": "Germany", "country_code": "DE", "woeid": "638242", "geoname_id": 2950159, "latitude": 52.5244, "longitude": 13.4105, "rgb": "d0c84a", "url": "http://www.dopplr.com/place/de/berlin"}},
    {"id": 112, "url": "http://www.dopplr.com/trip/tester/112", "start": "2014-03-01", "finish": "2014-03-10", "outgoing_transport_type": "plane", "return_transport_type": "plane", "tag": [],
     "city": {"name": "Tokyo", "country": "Japan", "country_code": "JP", "woeid": "1118370", "geoname_id": 1850147, "latitude": 35.6895, "longitude": 139.692, "rgb": "a04ad0", "url": "http://www.dopplr.com/place/jp/tokyo"}}
  ]
}
```

The trips are deliberately listed in date order here, but `load_trips` must sort anyway; a test shuffles them.

- [ ] **Step 2: Create `tests/fixtures/export/trips.ics`**

The second line of the Boston `DESCRIPTION` starts with a single space (an iCalendar folded line). Keep it.

```
BEGIN:VCALENDAR
X-WR-CALNAME:Dopplr trips for Test Traveller
VERSION:2.0
CALSCALE:GREGORIAN
PRODID:-//dopplr.com//
BEGIN:VEVENT
DTEND;VALUE=DATE:20070904
UID:fixture101@dopplr.com
DESCRIPTION:Mostly in New Hampshire\, but I flew in and out of Bos
 ton.\n\nNo notes so far.
GEO:42.3584;-71.0598
SUMMARY:in Boston
DTSTART;VALUE=DATE:20070828
LOCATION:Boston\, MA\, United States
END:VEVENT
BEGIN:VEVENT
DTEND;VALUE=DATE:20080310
UID:fixture104@dopplr.com
DESCRIPTION:Conference week.\n\nDim sum every day.
SUMMARY:in Hong Kong
DTSTART;VALUE=DATE:20080301
LOCATION:Hong Kong\, Hong Kong
END:VEVENT
BEGIN:VEVENT
DTEND;VALUE=DATE:20090105
UID:fixture107@dopplr.com
DESCRIPTION:No notes so far.
SUMMARY:in New York
DTSTART;VALUE=DATE:20081228
LOCATION:New York\, NY\, United States
END:VEVENT
END:VCALENDAR
```

- [ ] **Step 3: Write the failing export tests**

`tests/test_export.py`:

```python
import json
import shutil
from datetime import date

import pytest

from helpers import FIXTURE_EXPORT, TODAY
from snaptrip.export import ExportError, load_trips, parse_ics, trip_status


def by_id(trips):
    return {trip["id"]: trip for trip in trips}


def test_loads_all_trips_sorted_by_date():
    trips = load_trips(FIXTURE_EXPORT, today=TODAY)
    assert [t["id"] for t in trips] == list(range(101, 113))


def test_sorts_trips_that_arrive_out_of_order(tmp_path):
    data = json.loads((FIXTURE_EXPORT / "full_data.json").read_text())
    data["trips"].reverse()
    (tmp_path / "full_data.json").write_text(json.dumps(data))
    trips = load_trips(tmp_path, today=TODAY)
    assert [t["id"] for t in trips] == list(range(101, 113))


def test_parses_dates_and_nick():
    boston = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))[101]
    assert boston["startdate"] == date(2007, 8, 28)
    assert boston["finishdate"] == date(2007, 9, 3)
    assert boston["nick"] == "tester"


def test_status_relative_to_today():
    trips = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))
    assert trips[111]["status"] == "Past"
    assert trips[112]["status"] == "Future"


@pytest.mark.parametrize("today, expected", [
    (date(2008, 2, 29), "Future"),
    (date(2008, 3, 1), "Ongoing"),
    (date(2008, 3, 8), "Ongoing"),
    (date(2008, 3, 9), "Past"),
])
def test_trip_status_boundaries(today, expected):
    # Matches the original: start <= today is under way; finish > today is ongoing.
    assert trip_status(date(2008, 3, 1), date(2008, 3, 9), today) == expected


def test_notes_from_ics():
    trips = by_id(load_trips(FIXTURE_EXPORT, today=TODAY))
    assert trips[101]["notes"] == "Mostly in New Hampshire, but I flew in and out of Boston."
    assert trips[104]["notes"] == "Conference week.\n\nDim sum every day."
    assert trips[107]["notes"] is None   # only "No notes so far."
    assert trips[102]["notes"] is None   # no matching event


def test_missing_ics_means_no_notes(tmp_path):
    shutil.copy(FIXTURE_EXPORT / "full_data.json", tmp_path / "full_data.json")
    trips = load_trips(tmp_path, today=TODAY)
    assert all(trip["notes"] is None for trip in trips)


def test_missing_full_data_is_an_export_error(tmp_path):
    with pytest.raises(ExportError, match="full_data.json"):
        load_trips(tmp_path, today=TODAY)


def test_parse_ics_unfolds_and_strips_parameters():
    events = parse_ics("BEGIN:VEVENT\nDTSTART;VALUE=DATE:20070828\nSUMMARY:in Bos\n ton\nEND:VEVENT\n")
    assert events == [{"DTSTART": "20070828", "SUMMARY": "in Boston"}]
```

- [ ] **Step 4: Run the tests to verify they fail**

Run: `uv run pytest tests/test_export.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snaptrip.export'`.

- [ ] **Step 5: Implement `snaptrip/export.py`**

```python
"""Load trips from a Dopplr data export directory."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

NO_NOTES = re.compile(r"(\n\n)?No notes so far\.\s*$")


class ExportError(Exception):
    pass


def trip_status(start, finish, today):
    """Past, Ongoing or Future, with the original's boundaries."""
    if start <= today:
        return "Ongoing" if finish > today else "Past"
    return "Future"


def parse_ics(text):
    """Return each VEVENT as a dict of property name to raw value."""
    text = re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n"))
    events, current = [], None
    for line in text.split("\n"):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            events.append(current)
            current = None
        elif current is not None and ":" in line:
            name, value = line.split(":", 1)
            current[name.split(";")[0]] = value
    return events


def _unescape(value):
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def _attach_notes(trips, events):
    for trip in trips:
        start = trip["startdate"].strftime("%Y%m%d")
        end = (trip["finishdate"] + timedelta(days=1)).strftime("%Y%m%d")  # DTEND is exclusive
        for event in events:
            if (event.get("DTSTART") == start and event.get("DTEND") == end
                    and _unescape(event.get("LOCATION", "")).startswith(trip["city"]["name"])):
                notes = NO_NOTES.sub("", _unescape(event.get("DESCRIPTION", ""))).strip()
                trip["notes"] = notes or None
                break


def load_trips(export_dir, today=None):
    export_dir = Path(export_dir)
    path = export_dir / "full_data.json"
    if not path.exists():
        raise ExportError(f"{path} not found; is export_dir pointing at a Dopplr export?")
    today = today or date.today()
    trips = [dict(trip) for trip in json.loads(path.read_text(encoding="utf-8")).get("trips", [])]
    for trip in trips:
        trip["startdate"] = date.fromisoformat(trip["start"])
        trip["finishdate"] = date.fromisoformat(trip["finish"])
        match = re.search(r"/trip/([^/]+)/", trip.get("url", ""))
        trip["nick"] = match.group(1) if match else None
        trip["status"] = trip_status(trip["startdate"], trip["finishdate"], today)
        trip["notes"] = None
    trips.sort(key=lambda t: (t["startdate"], t["finishdate"], t["id"]))
    ics = export_dir / "trips.ics"
    if ics.exists():
        _attach_notes(trips, parse_ics(ics.read_text(encoding="utf-8")))
    return trips
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `uv run pytest tests/test_export.py -v`
Expected: 12 passed.

- [ ] **Step 7: Commit**

```bash
git add snaptrip/export.py tests/test_export.py tests/fixtures/export
git commit -m "Load trips and notes from a Dopplr export"
```

---

### Task 3: Golden output from the original Python 2 code

**Files:**
- Create: `tests/golden/harness.py`, `tests/golden/README.md`, `tests/golden/fixture.json` (generated)

**Interfaces:**
- Consumes: `tests/fixtures/export/`, `tests/fixtures/home_city.json`.
- Produces: `tests/golden/fixture.json` with this shape, consumed by Tasks 4–6:
  ```
  {"today": "2014-01-01",
   "trips": [{"id", "status", "origin", "return", "distance": {"out", "return"}, "overlap"}],
   "stats": {"front": {...}, "helvetica": {...}, "detail": {...},
             "years": {"2007": {...} | null, ...}},
   "links": {"101": {...}, ...}}
  ```
  Stats and links are normalised: dict keys are strings, dates are `YYYY-MM-DD`, and any trip dict inside them is replaced by `{"trip": <id>}`.

This task needs Docker running. On macOS: `open -a Docker`, then wait until `docker info` succeeds.

- [ ] **Step 1: Write the harness**

`tests/golden/harness.py` (Python 2.7 code; it never runs under Python 3):

```python
# -*- coding: utf-8 -*-
"""Run the original 2008 snaptrip stats code over an export and dump golden JSON.

Runs under Python 2.7 only. See README.md in this directory.

    python tests/golden/harness.py EXPORT_DIR HOME_CITY_JSON TODAY OUT_JSON
"""
import copy
import datetime as _dt
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "original"))


def _module(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
    parent, _, child = name.rpartition(".")
    if parent:
        setattr(sys.modules[parent], child, module)
    return module


class _Stub(object):
    def __init__(self, *args, **kwargs):
        pass


# Stub everything main.py imports that the stats functions do not use.
_module("google")
_module("google.appengine")
_module("google.appengine.api")
for _name in ("mail", "memcache", "urlfetch"):
    _module("google.appengine.api." + _name)
_module("google.appengine.ext")
_module("google.appengine.ext.webapp", RequestHandler=_Stub, WSGIApplication=_Stub)
_module("google.appengine.ext.webapp.template")
_module("google.appengine.ext.webapp.util", run_wsgi_app=lambda app: None)
_module("appengine_utilities")
_module("appengine_utilities.sessions")
_module("flickrapi")
_module("feedparser")
_module("jinja2", Environment=_Stub, FileSystemLoader=_Stub)

import main  # noqa: E402  (the original snaptrip main.py)


def normalise(obj):
    if isinstance(obj, dict):
        if "id" in obj and "start" in obj and "city" in obj:
            return {"trip": obj["id"]}
        return dict(((k if isinstance(k, basestring) else str(k)), normalise(v))
                    for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return [normalise(v) for v in obj]
    if isinstance(obj, _dt.date):
        return obj.strftime("%Y-%m-%d")
    return obj


def run(export_dir, home_city_path, today, out_path):
    year, month, day = [int(part) for part in today.split("-")]

    class FixedDatetime(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(year, month, day, 12, 0, 0)

    main.datetime = FixedDatetime

    data = json.load(open(os.path.join(export_dir, "full_data.json")))
    trips = sorted(data["trips"], key=lambda t: (t["start"], t["finish"], t["id"]))
    home_city = json.load(open(home_city_path))
    trips = main.prettify_trips(trips)
    trips = main.get_trip_distances(trips, {"home_city": home_city})

    golden = {"today": today, "trips": [], "stats": {"years": {}}, "links": {}}
    for trip in trips:
        golden["trips"].append({
            "id": trip["id"],
            "status": trip["status"],
            "origin": trip["origin"]["name"],
            "return": trip["return"]["name"],
            "distance": trip["distance"],
            "overlap": trip.get("overlap", False),
        })
    for kind in ("front", "helvetica", "detail"):
        golden["stats"][kind] = normalise(main.build_stats(copy.deepcopy(trips), kind))

    detail = main.build_stats(copy.deepcopy(trips), "detail")
    for stat_year in detail["ordered"]["years"]:
        try:
            result = main.build_stats(copy.deepcopy(trips), "detail", stat_year)
        except ValueError:
            # The original's "no entries" log line has a broken format string.
            result = False
        golden["stats"]["years"][str(stat_year)] = normalise(result) if result else None

    for trip in trips:
        golden["links"][str(trip["id"])] = normalise(main.links_for_trip({"trip": trips}, trip["id"]))

    with open(out_path, "w") as handle:
        json.dump(golden, handle, indent=1, sort_keys=True)


if __name__ == "__main__":
    run(*sys.argv[1:5])
```

- [ ] **Step 2: Write `tests/golden/README.md`**

````markdown
# Golden output from the original snaptrip

`fixture.json` is what the original 2008 Python 2 code (git revision `dd630f6`)
produces for the fixture export in `tests/fixtures/export`. The Python 3 port
is tested against it.

To regenerate it (needs Docker):

```bash
mkdir -p tests/golden/original
git archive dd630f6 main.py colors | tar -x -C tests/golden/original
docker run --rm -v "$PWD":/work -w /work python:2.7 bash -c \
  "pip install -q 'geopy<2' && python tests/golden/harness.py \
   tests/fixtures/export tests/fixtures/home_city.json 2014-01-01 tests/golden/fixture.json"
```

`tests/golden/original/` is ignored by git.

geopy 1.23 (the last version supporting Python 2) uses the same geodesic
distance as current geopy, so distances are compared exactly.

For a real export, write its home city to `data/home_city.json` and run the
same command with `data`, `data/home_city.json` and `data/golden/real.json`
(create `data/golden/` first). `tests/test_golden_real.py` uses it when present.
````

- [ ] **Step 3: Generate the fixture golden file**

```bash
mkdir -p tests/golden/original
git archive dd630f6 main.py colors | tar -x -C tests/golden/original
docker run --rm -v "$PWD":/work -w /work python:2.7 bash -c \
  "pip install -q 'geopy<2' && python tests/golden/harness.py \
   tests/fixtures/export tests/fixtures/home_city.json 2014-01-01 tests/golden/fixture.json"
```

Expected: exits 0 and writes `tests/golden/fixture.json`. If an import fails, the traceback names the module: add a `_module(...)` stub for it in the harness and re-run.

- [ ] **Step 4: Sanity-check the golden file**

```bash
uv run python - <<'EOF'
import json
g = json.load(open("tests/golden/fixture.json"))
print(len(g["trips"]), "trips")
print({t["id"]: (t["origin"], t["return"], t["overlap"]) for t in g["trips"] if t["id"] in (103, 106, 108)})
print("years:", sorted(g["stats"]["years"]), "2011 ->", g["stats"]["years"]["2011"])
print("links for 101:", g["links"]["101"])
print("top country:", g["stats"]["detail"]["ordered"]["countries"][0], "rgb", g["stats"]["detail"]["rgb"])
EOF
```

Expected:
- `12 trips`
- 103 has origin `Paris`; 106 has origin `Edinburgh`; 108 has origin and return `New York` and overlap `True`
- years `2007, 2008, 2009, 2010, 2011, 2013`, and `2011 -> None`
- `links for 101: {}` (the original's first-trip bug)
- top country `Australia`

- [ ] **Step 5: Commit**

```bash
git add tests/golden/harness.py tests/golden/README.md tests/golden/fixture.json
git commit -m "Add golden output from the original Python 2 stats code"
```

---

### Task 4: Colours and trip distances

**Files:**
- Create: `snaptrip/colours.py`, `snaptrip/stats.py`, `tests/golden_compare.py`, `tests/test_colours.py`, `tests/test_distances.py`
- Modify: `tests/conftest.py`

**Interfaces:**
- Consumes: `load_trips` (Task 2), `tests/golden/fixture.json` (Task 3).
- Produces:
  - `snaptrip.colours.from_hex(hex6: str) -> HSB`; `HSB` has `.saturate(step)`, `.lighten(step)`, `.desaturate(step)` (each returns a new `HSB`) and `.rgb -> (r, g, b)` floats in 0–1; `colours.hex_from(colour: HSB) -> str` (six hex digits, no `#`).
  - `snaptrip.stats.trip_distances(trips, home_city) -> trips`. It mutates and returns the list, adding `origin` (city dict), `return` (city dict), `distance` (`{"out": int km, "return": int km}`) and, for overlapping trips, `overlap: True`.
  - `tests/golden_compare.py`: `GOLDEN` (the loaded fixture golden), `normalise(obj)`.
  - `tests/conftest.py` fixture `trips` → fresh fixture trips with distances.

- [ ] **Step 1: Write the failing colour tests**

`tests/test_colours.py`:

```python
from snaptrip.colours import from_hex, hex_from


def test_round_trip():
    assert hex_from(from_hex("59ead8")) == "59ead8"


def test_lighten_clamps_brightness():
    assert hex_from(from_hex("ff0000").lighten(0.5)) == "ff0000"


def test_desaturate_fully_gives_grey_at_same_brightness():
    assert hex_from(from_hex("ff0000").desaturate(1)) == "ffffff"


def test_saturate_then_lighten_grey_stays_grey():
    # Grey has no hue; saturating it keeps hue 0, so it turns red.
    assert hex_from(from_hex("808080").saturate(1).lighten(0.5)) == "ff0000"


def test_operations_return_new_colours():
    colour = from_hex("336699")
    colour.lighten(0.5)
    assert hex_from(colour) == "336699"
```

- [ ] **Step 2: Run the colour tests to verify they fail**

Run: `uv run pytest tests/test_colours.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snaptrip.colours'`.

- [ ] **Step 3: Implement `snaptrip/colours.py`**

This ports the conversion formulas from NodeBox's `colors` library verbatim rather than using `colorsys`. `colorsys` rounds differently in the last bit, which can flip a `int(x * 255)`.

```python
"""The few NodeBox colour operations that build_stats uses.

Ported verbatim from the NodeBox `colors` library (vendored in the original
snaptrip), including its HSB clamping, so the generated colours match.
"""
from math import floor


def _hsb_to_rgb(h, s, v):
    if s == 0:
        return v, v, v
    h = h / (60.0 / 360)
    i = floor(h)
    f = h - i
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    if i == 0:
        return v, t, p
    if i == 1:
        return q, v, p
    if i == 2:
        return p, v, t
    if i == 3:
        return p, q, v
    if i == 4:
        return t, p, v
    return v, p, q


def _rgb_to_hsb(r, g, b):
    h = s = 0
    v = max(r, g, b)
    d = v - min(r, g, b)
    if v != 0:
        s = d / float(v)
    if s != 0:
        if r == v:
            h = 0 + (g - b) / d
        elif g == v:
            h = 2 + (b - r) / d
        else:
            h = 4 + (r - g) / d
    h = h * (60.0 / 360)
    if h < 0:
        h = h + 1.0
    return h, s, v


def _clamp(value):
    return max(0, min(value, 1))


class HSB:
    def __init__(self, h, s, brightness, clamp=True):
        if clamp:
            h, s, brightness = _clamp(min(h, 0.99999999)), _clamp(s), _clamp(brightness)
        self.h, self.s, self.brightness = h, s, brightness

    @property
    def rgb(self):
        return _hsb_to_rgb(self.h, self.s, self.brightness)

    def saturate(self, step=0.1):
        return HSB(self.h, self.s + step, self.brightness)

    def desaturate(self, step=0.1):
        return HSB(self.h, self.s - step, self.brightness)

    def lighten(self, step=0.1):
        return HSB(self.h, self.s, self.brightness + step)


def from_hex(hex6):
    hex6 = hex6.lstrip("#")
    r, g, b = (int(hex6[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    # A colour made from RGB keeps its HSB unclamped, as in NodeBox.
    return HSB(*_rgb_to_hsb(r, g, b), clamp=False)


def hex_from(colour):
    r, g, b = colour.rgb
    return "%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
```

- [ ] **Step 4: Run the colour tests to verify they pass**

Run: `uv run pytest tests/test_colours.py -v`
Expected: 5 passed.

- [ ] **Step 5: Add the golden comparison helpers and the `trips` fixture**

`tests/golden_compare.py`:

```python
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
```

Replace `tests/conftest.py` with:

```python
"""Shared pytest fixtures."""
import pytest

from helpers import FIXTURE_EXPORT, HOME_CITY, TODAY
from snaptrip.export import load_trips
from snaptrip.stats import trip_distances


@pytest.fixture
def trips():
    """Fixture trips with distances, freshly loaded for each test."""
    return trip_distances(load_trips(FIXTURE_EXPORT, today=TODAY), HOME_CITY)
```

- [ ] **Step 6: Write the failing distance tests**

`tests/test_distances.py`:

```python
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
```

- [ ] **Step 7: Run the distance tests to verify they fail**

Run: `uv run pytest tests/test_distances.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snaptrip.stats'` (raised from `conftest.py`).

- [ ] **Step 8: Implement `trip_distances` in a new `snaptrip/stats.py`**

```python
"""Trip statistics, ported from the 2008 snaptrip main.py.

The port reproduces the original's results exactly (checked against golden
output from the Python 2 code), except for the deliberate fixes noted in
links_for_trip and the division-by-zero guards in build_stats.
"""
from datetime import timedelta

from geopy.distance import geodesic


def _km(a, b):
    return int(geodesic((a["latitude"], a["longitude"]), (b["latitude"], b["longitude"])).km)


def trip_distances(trips, home_city):
    """Work out where each trip started and ended, and how far each leg was.

    Every trip starts and ends at home unless it chains on from, or sits
    inside, the previous trip. Trips must be sorted by date.
    """
    previous = None
    for trip in trips:
        trip["origin"] = home_city
        trip["return"] = home_city
        if previous:
            if trip["startdate"] < previous["finishdate"]:
                trip["origin"] = previous["city"]
                trip["overlap"] = True
            if trip["finishdate"] < previous["finishdate"]:
                trip["return"] = previous["city"]
            if trip["startdate"] == previous["finishdate"]:
                trip["origin"] = previous["city"]
                previous["return"] = trip["city"]
            if trip["startdate"] - timedelta(days=1) == previous["finishdate"]:
                trip["origin"] = previous["city"]
                previous["return"] = trip["city"]
        previous = trip

    for trip in trips:
        trip["distance"] = {
            "out": _km(trip["origin"], trip["city"]),
            "return": _km(trip["city"], trip["return"]),
        }
    return trips
```

- [ ] **Step 9: Run the tests to verify they pass**

Run: `uv run pytest tests/test_colours.py tests/test_distances.py -v`
Expected: all passed (5 colour tests, 12 golden parametrised cases and 3 chain tests).

If a golden distance differs by exactly 1 km, geopy's geodesic implementation changed between versions. Stop and report it rather than loosening the test.

- [ ] **Step 10: Commit**

```bash
git add snaptrip/colours.py snaptrip/stats.py tests/golden_compare.py tests/conftest.py tests/test_colours.py tests/test_distances.py
git commit -m "Port trip distances and NodeBox colour operations"
```

---

### Task 5: build_stats

**Files:**
- Modify: `snaptrip/stats.py`, `tests/golden_compare.py`
- Create: `tests/test_build_stats.py`

**Interfaces:**
- Consumes: `trips` fixture, `GOLDEN`, `normalise`, `snaptrip.colours`.
- Produces: `snaptrip.stats.build_stats(trips, kind, statyear=None) -> dict | None`. `kind` is `"front"`, `"helvetica"` or `"detail"`. `statyear` is an `int` or `None`. It returns `None` when `statyear` has no counted trips. The returned dict has the original's keys: `countries`, `cities`, `years`, `months`, `home`, `away`, `future`, `types`, `ordered`, `trips`, optional `current`, and for detail `rgb`, `rgb_start`, `top_year_trips`, `trips_per_block`, `block_width`. Each country has `code` and, in detail stats, `rgb_scaled`. Also `stats.NUMBERS` (the list "no" … "ten"). `golden_compare.assert_stats_match(actual, expected)`.

`build_stats` must be a line-by-line port. The rules:
- Python 2 integer `/` between ints becomes `//`.
- `sorted(d, cmp)` becomes `sorted(d, key=cmp_to_key(...))`.
- `md5.new(country)` becomes `hashlib.md5(country.encode("utf-8"))`.
- `not country.find("United")` means "starts with", so use `startswith`.
- Dates are `datetime.date`, so `datetime(year, 12, 31)` becomes `date(year, 12, 31)`.

There are two deliberate deviations:
1. Return early when there are no past trips. The original raises `IndexError`.
2. Guard every scaling divisor with `or 1`. This changes nothing when the divisor is non-zero.

- [ ] **Step 1: Add the stats comparison helper to `tests/golden_compare.py`**

Append:

```python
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
```

- [ ] **Step 2: Write the failing build_stats tests**

`tests/test_build_stats.py`:

```python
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
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `uv run pytest tests/test_build_stats.py -v`
Expected: FAIL with `ImportError: cannot import name 'build_stats'`.

- [ ] **Step 4: Implement `build_stats`**

Add to the imports at the top of `snaptrip/stats.py`:

```python
import hashlib
from datetime import date, timedelta
from functools import cmp_to_key

from geopy.distance import geodesic

from snaptrip import colours
```

(This replaces the existing `from datetime import timedelta` and `geopy` import lines.)

Append to `snaptrip/stats.py`:

```python
NUMBERS = ["no", "one", "two", "three", "four", "five", "six",
           "seven", "eight", "nine", "ten"]


def _new_year():
    return {"duration": 0, "trips": 0, "away": {}, "home": {}, "distance": 0}


def _descending(table, field, as_int=False):
    def compare(x, y):
        a, b = table[y][field], table[x][field]
        return int(a) - int(b) if as_int else a - b
    return cmp_to_key(compare)


def build_stats(trips, kind, statyear=None):
    """Aggregate past trips by country, city, year, month and transport type.

    kind is "front", "helvetica" or "detail" (detail needs trip distances).
    With statyear, only trips starting that year are counted; returns None
    if there are none.
    """
    stats = {"countries": {}, "cities": {}, "years": {}, "months": {},
             "home": {"trips": 0, "duration": 0},
             "away": {"trips": 0, "duration": 0},
             "future": 0, "types": {}, "ordered": {}, "trips": 0}
    if not trips:
        return stats

    for trip in trips:
        if trip["status"] != "Past":
            if trip["status"] == "Ongoing":
                stats["current"] = trip["city"]["name"]
            else:
                stats["future"] += 1
            continue

        if statyear and trip["startdate"].year != statyear:
            stats["years"][trip["startdate"].year] = {"duration": 0, "trips": 0, "away": {}, "home": {}}
            continue

        stats["trips"] += 1
        duration = (trip["finishdate"] - trip["startdate"]).days
        trip["duration"] = duration

        country = trip["city"]["country"]
        display = inline = country
        if country.startswith("United"):
            inline = "the " + country
        if country.startswith("Hong Kong"):
            display = inline = "Hong Kong"

        if country not in stats["countries"]:
            stats["countries"][country] = {
                "duration": 0, "trips": 0, "display": display, "inline": inline,
                "code": trip["city"]["country_code"],
                "rgb": hashlib.md5(country.encode("utf-8")).hexdigest()[0:6]}
        stats["countries"][country]["duration"] += duration
        stats["countries"][country]["trips"] += 1

        if kind == "detail":
            if "return_transport_type" in trip:
                types = stats["types"].setdefault(
                    trip["return_transport_type"], {"trips": 0, "journeys": 0, "distance": 0})
                types["trips"] += 0.5
                types["distance"] += trip["distance"]["return"]
            if "outgoing_transport_type" in trip:
                types = stats["types"].setdefault(
                    trip["outgoing_transport_type"], {"trips": 0, "journeys": 0, "distance": 0})
                types["trips"] += 0.5
                types["distance"] += trip["distance"]["out"]

        city = trip["city"]["name"]
        if city not in stats["cities"]:
            stats["cities"][city] = {
                "duration": 0, "trips": 0, "dist_to": 0, "dist_from": 0,
                "rgb": trip["city"]["rgb"], "country": country,
                "id": trip["city"]["woeid"], "trip_list": [],
                "code": trip["city"]["country_code"]}
        stats["cities"][city]["duration"] += duration
        stats["cities"][city]["trips"] += 1
        if kind != "front":
            stats["cities"][city]["trip_list"].append(trip)

        year = trip["startdate"].year
        if year not in stats["years"]:
            stats["years"][year] = _new_year()
        if year == trip["finishdate"].year:
            stats["years"][year]["duration"] += duration
            stats["years"][year]["trips"] += 1
            if kind == "detail":
                stats["years"][year]["distance"] += trip["distance"]["out"] + trip["distance"]["return"]
        elif trip["finishdate"].year - year == 1:
            # Spans one New Year: days and outward distance to the first
            # year, remaining days and return distance to the second.
            stats["years"][year]["duration"] += (date(year, 12, 31) - trip["startdate"]).days
            stats["years"][year]["trips"] += 1
            if kind == "detail":
                stats["years"][year]["distance"] += trip["distance"]["out"]
            year = trip["finishdate"].year
            if year not in stats["years"]:
                stats["years"][year] = _new_year()
            stats["years"][year]["duration"] += (trip["finishdate"] - date(year, 1, 1)).days
            if kind == "detail":
                stats["years"][year]["distance"] += trip["distance"]["return"]

        if kind == "detail":
            month = stats["months"].setdefault(
                trip["startdate"].month, {"trips": 0, "duration": 0, "cities": []})
            month["trips"] += 1
            month["duration"] += duration
            month["cities"].append(trip)

    ordered = stats["ordered"]
    ordered["years"] = sorted(stats["years"], reverse=True)
    ordered["types"] = sorted(stats["types"], key=_descending(stats["types"], "trips", as_int=True))
    ordered["years_by_trip"] = sorted(stats["years"], key=_descending(stats["years"], "trips"))
    ordered["years_by_days"] = sorted(stats["years"], key=_descending(stats["years"], "duration"))
    if not statyear:
        ordered["years_by_dist"] = sorted(stats["years"], key=_descending(stats["years"], "distance"))
    ordered["countries"] = sorted(stats["countries"], key=_descending(stats["countries"], "duration"))
    ordered["cities"] = sorted(stats["cities"], key=_descending(stats["cities"], "duration"))

    if statyear and statyear not in ordered["years"]:
        return None
    if not stats["trips"]:
        return stats  # deviation: the original raised IndexError below

    if kind == "detail":
        lightened = colours.from_hex(stats["countries"][ordered["countries"][0]]["rgb"]).saturate(1).lighten(0.5)
        stats["rgb"] = colours.hex_from(lightened)
        stats["rgb_start"] = colours.hex_from(lightened.desaturate(0.8))

        top_duration = stats["countries"][ordered["countries"][0]]["duration"] or 1
        for country in stats["countries"].values():
            scaled = 100 * country["duration"] // top_duration
            country["scaled"] = scaled
            country["rgb_scaled"] = colours.hex_from(
                lightened.desaturate((float(100 - scaled) / 100) * 0.8))

        if stats["types"]:
            top_trip = int(stats["types"][ordered["types"][0]]["trips"]) or 1
            for transport in stats["types"].values():
                transport["scaled"] = 240 * int(transport["trips"]) // top_trip
                transport["journeys"] = int(transport["trips"] * 2)

        top_year_by_days = ordered["years_by_days"][0]
        top_year_days = stats["years"][top_year_by_days]["duration"] or 1
        if not statyear:
            top_year_dist = stats["years"][ordered["years_by_dist"][0]]["distance"] or 1

    top_year_trips = stats["years"][ordered["years_by_trip"][0]]["trips"] or 1

    if kind == "detail":
        trips_per_block = 1
        while 90 * trips_per_block // top_year_trips < 10:
            trips_per_block += 1
        stats["top_year_trips"] = top_year_trips
        stats["trips_per_block"] = trips_per_block
        stats["block_width"] = 90 * trips_per_block // top_year_trips

        top_days = stats["years"][top_year_by_days]["duration"]
        for year, entry in stats["years"].items():
            if year == top_year_by_days:
                stats["away"]["days"] = top_days / 3.66
                stats["home"]["days"] = (366 - top_days) / 3.66
            entry["away"]["days"] = top_days / 3.66
            entry["home"]["days"] = (366 - top_days) / 3.66
            entry["duration_scaled"] = int(240 * entry["duration"] // top_year_days)
            entry["trips_scaled"] = int(240 * entry["trips"] // top_year_trips)
            if not statyear:
                entry["dist_scaled"] = int(240 * entry["distance"] // top_year_dist)
            entry["trips_blocks"] = float(entry["trips"]) / trips_per_block
            entry["trips_blocks_l"] = [True] * (entry["trips"] // trips_per_block)
            entry["trips_blocks_r"] = int(
                (entry["trips_blocks"] - len(entry["trips_blocks_l"])) * stats["block_width"])

    return stats
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_build_stats.py -v`
Expected: all passed.

If a golden comparison fails, the assertion diff names the key. Find that key's computation in `git show dd630f6:main.py` (lines 1358–1609) and make the port match it. Don't change the golden file.

- [ ] **Step 6: Run the whole suite**

Run: `uv run pytest -q`
Expected: all passed.

- [ ] **Step 7: Commit**

```bash
git add snaptrip/stats.py tests/golden_compare.py tests/test_build_stats.py
git commit -m "Port build_stats from the original snaptrip"
```

---

### Task 6: links_for_trip

**Files:**
- Modify: `snaptrip/stats.py`
- Create: `tests/test_links.py`

**Interfaces:**
- Consumes: `trips` fixture, `GOLDEN`, `normalise`.
- Produces: `snaptrip.stats.links_for_trip(trips, trip_id: int) -> dict`. It may contain `prev` and `next` (`{"id", "status", "city"}`), `city_prev` and `city_next` (`{"id", "status"}`), and always `city_ids` (list of ids) when the trip exists. It returns `{}` for an unknown id.

There are two deliberate fixes to the original:
1. The first trip gets links. The original's `if not trip_index` treated index 0 as not found.
2. `city_prev` and `city_next` carry the status of the trip they point at. The original indexed the global status list with a per-city index.

- [ ] **Step 1: Write the failing tests**

`tests/test_links.py`:

```python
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_links.py -v`
Expected: FAIL with `ImportError: cannot import name 'links_for_trip'`.

- [ ] **Step 3: Implement `links_for_trip`**

Append to `snaptrip/stats.py`:

```python
def links_for_trip(trips, trip_id):
    """Previous and next trips overall, and previous and next trips to the same city."""
    index = next((i for i, trip in enumerate(trips) if trip["id"] == trip_id), None)
    if index is None:
        return {}
    this = trips[index]

    def summary(trip):
        return {"id": trip["id"], "status": trip["status"], "city": trip["city"]["name"]}

    links = {}
    if index > 0:
        links["prev"] = summary(trips[index - 1])
    if index < len(trips) - 1:
        links["next"] = summary(trips[index + 1])

    same_city = [trip for trip in trips if trip["city"]["name"] == this["city"]["name"]]
    city_index = next(i for i, trip in enumerate(same_city) if trip["id"] == trip_id)
    if city_index > 0:
        before = same_city[city_index - 1]
        links["city_prev"] = {"id": before["id"], "status": before["status"]}
    if city_index < len(same_city) - 1:
        after = same_city[city_index + 1]
        links["city_next"] = {"id": after["id"], "status": after["status"]}
    links["city_ids"] = [trip["id"] for trip in same_city]
    return links
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_links.py -v`
Expected: all passed.

- [ ] **Step 5: Commit**

```bash
git add snaptrip/stats.py tests/test_links.py
git commit -m "Port links_for_trip, fixing first-trip and city-status bugs"
```

---

### Task 7: Flickr fetching and cache

**Files:**
- Create: `snaptrip/flickr.py`, `tests/test_flickr_fetch.py`

**Interfaces:**
- Consumes: trip dicts (`id`, `start`, `finish`, `city.name`).
- Produces (in `snaptrip.flickr`):
  - `FlickrError(Exception)`
  - `requests_get(url, params) -> dict` (real HTTP; tests never call it)
  - `call(http_get, api_key, method, **params) -> dict` (raises `FlickrError` unless `stat == "ok"`)
  - `search_all(http_get, api_key, nsid, **criteria) -> list[dict]`
  - `resolve_nsid(user, api_key, cache_dir, http_get=None) -> str`
  - `cache_path(cache_dir, trip_id) -> Path` (`<cache_dir>/flickr/trip-<id>.json`)
  - `fetch_all(trips, api_key, nsid, cache_dir, http_get=None, refresh=False, now=None, report=print) -> list[tuple[int, str]]` (the failures)

  `http_get(url, params)` takes the REST URL and a dict of query parameters and returns the decoded JSON dict.

- [ ] **Step 1: Write the failing tests**

`tests/test_flickr_fetch.py`:

```python
import json
from datetime import datetime

import pytest

from snaptrip import flickr

NSID = "48600109393@N01"
BOSTON = {"id": 101, "start": "2007-08-28", "finish": "2007-09-03", "city": {"name": "Boston"}}
PARIS = {"id": 102, "start": "2007-11-10", "finish": "2007-11-14", "city": {"name": "Paris"}}
NOW = datetime(2026, 10, 2, 12, 0, 0)


def photo(photo_id, datetaken="2007-08-29 10:00:00"):
    return {"id": photo_id, "owner": NSID, "title": f"Photo {photo_id}",
            "datetaken": datetaken, "latitude": 0, "longitude": 0, "accuracy": 0,
            "url_sq": f"https://live.staticflickr.com/1/{photo_id}_s.jpg"}


def page(photos, number=1, pages=1):
    return {"stat": "ok", "photos": {"page": number, "pages": pages, "photo": photos}}


class FakeFlickr:
    """Answers flickr.photos.search by (criterion, page) and records every call."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def __call__(self, url, params):
        assert url == flickr.REST_URL
        self.calls.append(params)
        criterion = params.get("machine_tags") or params.get("min_taken_date") or params.get("username")
        response = self.responses[(criterion, params.get("page", "1"))]
        if isinstance(response, Exception):
            raise response
        return response


def boston_responses(tagged=None, dated=None):
    return {
        ("dopplr:trip=101", "1"): tagged or page([photo("1")]),
        ("2007-08-28 00:00:00", "1"): dated or page([photo("1"), photo("2")]),
    }


def test_call_raises_on_failure():
    fake = lambda url, params: {"stat": "fail", "code": 100, "message": "Invalid API Key"}
    with pytest.raises(flickr.FlickrError, match="Invalid API Key"):
        flickr.call(fake, "key", "flickr.test.echo")


def test_call_sends_standard_parameters():
    fake = FakeFlickr({("someone", "1"): {"stat": "ok", "user": {"nsid": NSID}}})
    flickr.call(fake, "key", "flickr.people.findByUsername", username="someone")
    params = fake.calls[0]
    assert params["api_key"] == "key"
    assert params["format"] == "json"
    assert params["nojsoncallback"] == "1"


def test_search_all_follows_pages():
    fake = FakeFlickr({
        ("dopplr:trip=101", "1"): page([photo("1")], number=1, pages=3),
        ("dopplr:trip=101", "2"): page([photo("2")], number=2, pages=3),
        ("dopplr:trip=101", "3"): page([photo("3")], number=3, pages=3),
    })
    photos = flickr.search_all(fake, "key", NSID, machine_tags="dopplr:trip=101")
    assert [p["id"] for p in photos] == ["1", "2", "3"]
    assert fake.calls[0]["per_page"] == "500"
    assert fake.calls[0]["extras"] == flickr.EXTRAS
    assert fake.calls[0]["user_id"] == NSID


def test_search_all_with_no_results_stops():
    fake = FakeFlickr({("dopplr:trip=101", "1"): page([], pages=0)})
    assert flickr.search_all(fake, "key", NSID, machine_tags="dopplr:trip=101") == []
    assert len(fake.calls) == 1


def test_resolve_nsid_passes_nsid_through_without_calling():
    def fail(url, params):
        raise AssertionError("should not call Flickr")
    assert flickr.resolve_nsid(NSID, "key", "unused", http_get=fail) == NSID


def test_resolve_nsid_looks_up_and_caches_username(tmp_path):
    fake = FakeFlickr({("someone", "1"): {"stat": "ok", "user": {"nsid": NSID}}})
    assert flickr.resolve_nsid("someone", "key", tmp_path, http_get=fake) == NSID
    assert flickr.resolve_nsid("someone", "key", tmp_path, http_get=fake) == NSID
    assert len(fake.calls) == 1


def test_fetch_all_writes_raw_tagged_and_dated_lists(tmp_path):
    fake = FakeFlickr(boston_responses())
    failures = flickr.fetch_all([BOSTON], "key", NSID, tmp_path, http_get=fake, now=NOW, report=lambda m: None)
    assert failures == []
    cached = json.loads(flickr.cache_path(tmp_path, 101).read_text())
    assert cached["fetched_at"] == "2026-10-02T12:00:00"
    assert [p["id"] for p in cached["tagged"]] == ["1"]
    assert [p["id"] for p in cached["dated"]] == ["1", "2"]
    dated_call = next(c for c in fake.calls if "min_taken_date" in c)
    assert dated_call["max_taken_date"] == "2007-09-03 23:59:59"


def test_fetch_all_skips_cached_trips_unless_refreshing(tmp_path):
    fake = FakeFlickr(boston_responses())
    flickr.fetch_all([BOSTON], "key", NSID, tmp_path, http_get=fake, now=NOW, report=lambda m: None)
    flickr.fetch_all([BOSTON], "key", NSID, tmp_path, http_get=fake, now=NOW, report=lambda m: None)
    assert len(fake.calls) == 2
    flickr.fetch_all([BOSTON], "key", NSID, tmp_path, http_get=fake, now=NOW, refresh=True, report=lambda m: None)
    assert len(fake.calls) == 4


@pytest.mark.parametrize("error", [
    {"stat": "fail", "code": 105, "message": "Service currently unavailable"},
    ConnectionError("network down"),
    ValueError("bad JSON"),
])
def test_failed_trip_is_reported_writes_nothing_and_others_continue(tmp_path, error):
    responses = {
        ("dopplr:trip=101", "1"): error,
        ("dopplr:trip=102", "1"): page([photo("5")]),
        ("2007-11-10 00:00:00", "1"): page([]),
    }
    fake = FakeFlickr(responses)
    failures = flickr.fetch_all([BOSTON, PARIS], "key", NSID, tmp_path, http_get=fake, now=NOW, report=lambda m: None)
    assert [trip_id for trip_id, _ in failures] == [101]
    assert not flickr.cache_path(tmp_path, 101).exists()
    assert flickr.cache_path(tmp_path, 102).exists()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_flickr_fetch.py -v`
Expected: FAIL with `ImportError: cannot import name 'flickr' from 'snaptrip'`.

- [ ] **Step 3: Implement fetching in a new `snaptrip/flickr.py`**

```python
"""Find the public Flickr photos taken on each trip.

Fetching (fetch_all) talks to Flickr and writes raw responses to a cache.
Merging (photos_for_trip) only reads the cache, so pages never wait on Flickr.
"""
import json
from datetime import datetime
from pathlib import Path

import requests

REST_URL = "https://www.flickr.com/services/rest/"
EXTRAS = "date_taken,geo,url_sq"


class FlickrError(Exception):
    pass


def requests_get(url, params):
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def call(http_get, api_key, method, **params):
    query = {"method": method, "api_key": api_key, "format": "json", "nojsoncallback": "1", **params}
    data = http_get(REST_URL, query)
    if data.get("stat") != "ok":
        raise FlickrError(data.get("message", "unknown Flickr error"))
    return data


def search_all(http_get, api_key, nsid, **criteria):
    """Every public photo of nsid's matching criteria, across all result pages."""
    photos, number = [], 1
    while True:
        data = call(http_get, api_key, "flickr.photos.search", user_id=nsid,
                    per_page="500", page=str(number), extras=EXTRAS,
                    sort="date-taken-asc", **criteria)
        photos.extend(data["photos"]["photo"])
        if number >= int(data["photos"]["pages"]):
            return photos
        number += 1


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1))
    temporary.replace(path)


def resolve_nsid(user, api_key, cache_dir, http_get=None):
    if "@N" in user:
        return user
    path = Path(cache_dir) / "flickr" / "user.json"
    if path.exists():
        cached = json.loads(path.read_text())
        if cached.get("user") == user:
            return cached["nsid"]
    data = call(http_get or requests_get, api_key, "flickr.people.findByUsername", username=user)
    nsid = data["user"]["nsid"]
    _write_json(path, {"user": user, "nsid": nsid})
    return nsid


def cache_path(cache_dir, trip_id):
    return Path(cache_dir) / "flickr" / f"trip-{trip_id}.json"


def _fetch_trip(trip, api_key, nsid, http_get, now):
    tagged = search_all(http_get, api_key, nsid, machine_tags=f"dopplr:trip={trip['id']}")
    dated = search_all(http_get, api_key, nsid,
                       min_taken_date=f"{trip['start']} 00:00:00",
                       max_taken_date=f"{trip['finish']} 23:59:59")
    return {"fetched_at": now.isoformat(timespec="seconds"), "tagged": tagged, "dated": dated}


def fetch_all(trips, api_key, nsid, cache_dir, http_get=None, refresh=False, now=None, report=print):
    """Fetch and cache photos for each trip; return [(trip_id, error message)] for failures."""
    http_get = http_get or requests_get
    failures = []
    for trip in trips:
        path = cache_path(cache_dir, trip["id"])
        if path.exists() and not refresh:
            continue
        try:
            data = _fetch_trip(trip, api_key, nsid, http_get, now or datetime.now())
        except (FlickrError, OSError, ValueError) as error:
            failures.append((trip["id"], str(error)))
            report(f"trip {trip['id']} ({trip['city']['name']}): failed: {error}")
            continue
        _write_json(path, data)
        report(f"trip {trip['id']} ({trip['city']['name']}): "
               f"{len(data['tagged'])} tagged, {len(data['dated'])} by date")
    return failures
```

`requests` exceptions subclass `OSError`, and its JSON decode error subclasses `ValueError`. That's why those two classes, plus `FlickrError`, are the ones caught.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_flickr_fetch.py -v`
Expected: all passed.

- [ ] **Step 5: Commit**

```bash
git add snaptrip/flickr.py tests/test_flickr_fetch.py
git commit -m "Fetch public Flickr photos per trip into a local cache"
```

---

### Task 8: Flickr merge

**Files:**
- Modify: `snaptrip/flickr.py`
- Create: `tests/test_flickr_merge.py`

**Interfaces:**
- Consumes: the cache format from Task 7.
- Produces:
  - `snaptrip.flickr.load_cache(cache_dir) -> dict[int, dict]`, keyed by trip id.
  - `photos_for_trip(trip_id, caches) -> dict | None`. It returns `None` when the trip has no cache entry. Otherwise it returns `{"photo": [...], "total", "subtotal", "tagtotal", "totag", "geototal", "fetched_at"}`, with all counts as `int`.
  - Each photo is the raw Flickr dict plus `tagged`, `dated`, `dopplr` (same as `tagged`), `geo`, `accurate`, `page_url`, and `latitude`/`longitude` as floats.

- [ ] **Step 1: Write the failing tests**

`tests/test_flickr_merge.py`:

```python
import json

from snaptrip import flickr

NSID = "48600109393@N01"


def photo(photo_id, datetaken="2007-08-29 10:00:00", lat=0, lon=0, accuracy=0):
    return {"id": photo_id, "owner": NSID, "title": f"Photo {photo_id}", "datetaken": datetaken,
            "latitude": lat, "longitude": lon, "accuracy": accuracy,
            "url_sq": f"https://live.staticflickr.com/1/{photo_id}_s.jpg"}


def entry(tagged=(), dated=()):
    return {"fetched_at": "2026-10-02T12:00:00", "tagged": list(tagged), "dated": list(dated)}


def test_no_cache_entry_returns_none():
    assert flickr.photos_for_trip(101, {}) is None


def test_empty_entry_has_zero_totals():
    photos = flickr.photos_for_trip(101, {101: entry()})
    assert photos["photo"] == []
    assert photos["total"] == 0


def test_union_marks_tagged_and_dated_and_sorts_by_date_taken():
    caches = {101: entry(
        tagged=[photo("1", "2007-08-30 09:00:00"), photo("3", "2007-12-01 09:00:00")],
        dated=[photo("1", "2007-08-30 09:00:00"), photo("2", "2007-08-29 09:00:00")])}
    photos = flickr.photos_for_trip(101, caches)
    assert [p["id"] for p in photos["photo"]] == ["2", "1", "3"]
    flags = {p["id"]: (p["tagged"], p["dated"], p["dopplr"]) for p in photos["photo"]}
    assert flags == {"1": (True, True, True), "2": (False, True, False), "3": (True, False, True)}
    assert (photos["total"], photos["subtotal"], photos["tagtotal"], photos["totag"]) == (3, 3, 2, 1)


def test_date_only_match_tagged_to_another_trip_is_dropped():
    caches = {
        102: entry(dated=[photo("7"), photo("8")]),
        103: entry(tagged=[photo("7")], dated=[photo("7"), photo("8")]),
    }
    assert [p["id"] for p in flickr.photos_for_trip(102, caches)["photo"]] == ["8"]
    assert sorted(p["id"] for p in flickr.photos_for_trip(103, caches)["photo"]) == ["7", "8"]


def test_untagged_photo_on_shared_day_appears_on_both_trips():
    caches = {102: entry(dated=[photo("8")]), 103: entry(dated=[photo("8")])}
    assert [p["id"] for p in flickr.photos_for_trip(102, caches)["photo"]] == ["8"]
    assert [p["id"] for p in flickr.photos_for_trip(103, caches)["photo"]] == ["8"]


def test_geo_accuracy_and_page_url():
    caches = {101: entry(dated=[
        photo("1", lat=51.4769, lon=0.0, accuracy=16),    # on the meridian
        photo("2", lat="42.35", lon="-71.06", accuracy="6"),
        photo("3"),
    ])}
    photos = {p["id"]: p for p in flickr.photos_for_trip(101, caches)["photo"]}
    assert (photos["1"]["geo"], photos["1"]["accurate"]) == (True, True)
    assert (photos["2"]["geo"], photos["2"]["accurate"]) == (True, False)
    assert photos["2"]["latitude"] == 42.35
    assert (photos["3"]["geo"], photos["3"]["accurate"]) == (False, False)
    assert photos["1"]["page_url"] == f"https://www.flickr.com/photos/{NSID}/1/"
    assert flickr.photos_for_trip(101, caches)["geototal"] == 2


def test_merge_does_not_mutate_the_cache():
    caches = {101: entry(dated=[photo("1")])}
    flickr.photos_for_trip(101, caches)
    assert "tagged" not in caches[101]["dated"][0]


def test_load_cache_reads_trip_files_only(tmp_path):
    directory = tmp_path / "flickr"
    directory.mkdir()
    (directory / "trip-101.json").write_text(json.dumps(entry(dated=[photo("1")])))
    (directory / "user.json").write_text(json.dumps({"user": "x", "nsid": NSID}))
    caches = flickr.load_cache(tmp_path)
    assert list(caches) == [101]


def test_load_cache_without_directory(tmp_path):
    assert flickr.load_cache(tmp_path / "missing") == {}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_flickr_merge.py -v`
Expected: FAIL with `AttributeError: module 'snaptrip.flickr' has no attribute 'photos_for_trip'`.

- [ ] **Step 3: Implement merging**

Append to `snaptrip/flickr.py`:

```python
def load_cache(cache_dir):
    """Every cached trip response, keyed by trip id."""
    caches = {}
    for path in sorted((Path(cache_dir) / "flickr").glob("trip-*.json")):
        caches[int(path.stem.removeprefix("trip-"))] = json.loads(path.read_text())
    return caches


def _tagged_index(caches):
    index = {}
    for trip_id, entry in caches.items():
        for photo in entry["tagged"]:
            index.setdefault(photo["id"], set()).add(trip_id)
    return index


def _decorate(photo, tagged, dated):
    latitude = float(photo.get("latitude") or 0)
    longitude = float(photo.get("longitude") or 0)
    geo = (latitude, longitude) != (0.0, 0.0)
    return {**photo,
            "latitude": latitude, "longitude": longitude,
            "tagged": tagged, "dated": dated, "dopplr": tagged,
            "geo": geo, "accurate": geo and int(photo.get("accuracy") or 0) > 9,
            "page_url": f"https://www.flickr.com/photos/{photo['owner']}/{photo['id']}/"}


def photos_for_trip(trip_id, caches):
    """Machine-tagged photos plus photos taken during the trip, or None if never fetched.

    A photo found only by date is left out if it is machine-tagged to a
    different trip.
    """
    entry = caches.get(trip_id)
    if entry is None:
        return None
    tagged_elsewhere = _tagged_index(caches)
    tagged_ids = {photo["id"] for photo in entry["tagged"]}
    dated_ids = {photo["id"] for photo in entry["dated"]}

    merged = {photo["id"]: photo for photo in entry["tagged"]}
    for photo in entry["dated"]:
        if photo["id"] in merged:
            continue
        if tagged_elsewhere.get(photo["id"], set()) - {trip_id}:
            continue
        merged[photo["id"]] = photo

    photos = [_decorate(photo, photo_id in tagged_ids, photo_id in dated_ids)
              for photo_id, photo in merged.items()]
    photos.sort(key=lambda photo: (photo.get("datetaken", ""), photo["id"]))
    total = len(photos)
    tagtotal = sum(photo["tagged"] for photo in photos)
    return {"photo": photos, "total": total, "subtotal": total,
            "tagtotal": tagtotal, "totag": total - tagtotal,
            "geototal": sum(photo["geo"] for photo in photos),
            "fetched_at": entry.get("fetched_at")}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_flickr_merge.py -v`
Expected: all passed.

- [ ] **Step 5: Commit**

```bash
git add snaptrip/flickr.py tests/test_flickr_merge.py
git commit -m "Merge tagged and date-matched photos for a trip"
```

---

### Task 9: World map SVG

**Files:**
- Create: `tools/prepare_countries.py`, `snaptrip/data/countries-110m.json` (generated), `snaptrip/worldmap.py`, `tests/test_worldmap.py`

**Interfaces:**
- Produces: `snaptrip.worldmap.render_svg(fills: dict[str, str]) -> str`. `fills` maps ISO alpha-2 codes to `#rrggbb`. The result is an SVG 440×190 with one `<path data-code="XX">` per country. Countries not in `fills` are `#ffffff`.

- [ ] **Step 1: Write the data preparation script**

`tools/prepare_countries.py`:

```python
"""Regenerate snaptrip/data/countries-110m.json from Natural Earth (public domain).

    uv run python tools/prepare_countries.py
"""
import json
import urllib.request
from pathlib import Path

SOURCE = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
          "master/geojson/ne_110m_admin_0_countries.geojson")
OUTPUT = Path(__file__).resolve().parent.parent / "snaptrip" / "data" / "countries-110m.json"


def country_code(properties):
    # Natural Earth leaves ISO_A2 as -99 for some countries (France, Norway);
    # ISO_A2_EH fills those gaps.
    for field in ("ISO_A2", "ISO_A2_EH"):
        code = properties.get(field)
        if code and code != "-99":
            return code
    return ""


def main():
    with urllib.request.urlopen(SOURCE) as response:
        features = json.load(response)["features"]
    countries = []
    for feature in features:
        code = country_code(feature["properties"])
        if code == "AQ":
            continue  # Antarctica is off the map
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        rings = [[[round(lon, 2), round(lat, 2)] for lon, lat in ring]
                 for polygon in polygons for ring in polygon]
        countries.append({"code": code, "name": feature["properties"].get("NAME", ""), "rings": rings})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(countries, separators=(",", ":")))
    print(f"wrote {len(countries)} countries to {OUTPUT}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Generate the data file**

Run: `uv run python tools/prepare_countries.py`
Expected: `wrote 176 countries to …/snaptrip/data/countries-110m.json` (176 is the current 110m count, give or take one). The file is roughly 150–250 KB.

Then check the codes the tests rely on:

```bash
uv run python -c "import json; c={x['code'] for x in json.load(open('snaptrip/data/countries-110m.json'))}; print(sorted(c & {'FR','GB','US','AU','DE','JP','NO','HK'}))"
```

Expected: `['AU', 'DE', 'FR', 'GB', 'JP', 'NO', 'US']`. `HK` is absent at this scale; that's expected and covered by a test.

- [ ] **Step 3: Write the failing tests**

`tests/test_worldmap.py`:

```python
import xml.etree.ElementTree as ET

from snaptrip.worldmap import render_svg

SVG = "{http://www.w3.org/2000/svg}"


def paths(svg):
    root = ET.fromstring(svg)
    return {path.get("data-code"): path for path in root.iter(f"{SVG}path")}


def test_is_well_formed_svg_of_the_old_map_size():
    root = ET.fromstring(render_svg({}))
    assert root.tag == f"{SVG}svg"
    assert (root.get("width"), root.get("height")) == ("440", "190")


def test_fills_visited_countries_and_leaves_others_white():
    found = paths(render_svg({"FR": "#123456", "AU": "#abcdef"}))
    assert found["FR"].get("fill") == "#123456"
    assert found["AU"].get("fill") == "#abcdef"
    assert found["GB"].get("fill") == "#ffffff"


def test_countries_missing_from_the_map_are_ignored():
    found = paths(render_svg({"HK": "#123456"}))
    assert "HK" not in found


def test_paths_stay_inside_the_frame_horizontally():
    for path in paths(render_svg({})).values():
        for token in path.get("d").replace("M", " ").replace("L", " ").replace("Z", " ").split():
            x = float(token.split(",")[0])
            assert -1 <= x <= 441
```

- [ ] **Step 4: Run the tests to verify they fail**

Run: `uv run pytest tests/test_worldmap.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snaptrip.worldmap'`.

- [ ] **Step 5: Implement `snaptrip/worldmap.py`**

```python
"""The overview page's world map: an SVG shaded by time spent in each country."""
import json
from functools import lru_cache
from html import escape
from pathlib import Path

WIDTH, HEIGHT = 440, 190          # the size of the old Google chart
LAT_TOP, LAT_BOTTOM = 84.0, -58.0  # crop the poles, as the old chart did
DATA = Path(__file__).parent / "data" / "countries-110m.json"


@lru_cache(maxsize=1)
def _countries():
    return json.loads(DATA.read_text())


def _point(lon, lat):
    x = (lon + 180) * WIDTH / 360
    y = (LAT_TOP - lat) * HEIGHT / (LAT_TOP - LAT_BOTTOM)
    return f"{x:.1f},{y:.1f}"


def render_svg(fills):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" class="worldmap" '
             f'width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">']
    for country in _countries():
        d = " ".join("M" + " L".join(_point(lon, lat) for lon, lat in ring) + " Z"
                     for ring in country["rings"])
        fill = fills.get(country["code"], "#ffffff")
        parts.append(f'<path d="{d}" fill="{escape(fill)}" fill-rule="evenodd" '
                     f'stroke="#bbbbbb" stroke-width="0.4" data-code="{escape(country["code"])}"/>')
    parts.append("</svg>")
    return "\n".join(parts)
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `uv run pytest tests/test_worldmap.py -v`
Expected: 4 passed.

- [ ] **Step 7: Commit**

```bash
git add tools/prepare_countries.py snaptrip/data/countries-110m.json snaptrip/worldmap.py tests/test_worldmap.py
git commit -m "Render the overview world map as SVG from Natural Earth"
```

---

### Task 10: Flask app with the index, Helvetica and overview pages

**Files:**
- Modify: `snaptrip/__init__.py`, `snaptrip/templates/includes/header.html`, `snaptrip/templates/index.html`, `snaptrip/templates/helvetica.html`, `snaptrip/templates/overview.html`, `snaptrip/templates/error.html`, `tests/conftest.py`
- Create: `snaptrip/views.py`, `snaptrip/static/vendor/jquery-3.7.1.min.js`, `tests/test_pages.py`

**Interfaces:**
- Consumes: `load_config`, `load_trips`, `trip_distances`, `build_stats`, `NUMBERS`, `render_svg`.
- Produces:
  - `snaptrip.create_app(config_path=None, today=None) -> Flask`. Without `config_path` it reads `$SNAPTRIP_CONFIG`, else `snaptrip.toml` in the working directory. It stores `app.config["SNAPTRIP"]` (a `Config`) and `app.extensions["snaptrip"] = {"trips": [...], "traveller": {"name", "nick", "home_city"}}`, and sets `FREEZER_DESTINATION` and `FREEZER_RELATIVE_URLS`.
  - Endpoints: `index` (`/`), `helvetica` (`/helvetica/`), `overview` (`/overview/`), `overview_year` (`/overview/year/<int:year>/`). Task 11 adds `trip`.
  - Template globals: `traveller`, `numbers`.
  - Test fixtures `app` and `client` in `tests/conftest.py`.

- [ ] **Step 1: Vendor jQuery**

```bash
mkdir -p snaptrip/static/vendor
curl -fsSL https://code.jquery.com/jquery-3.7.1.min.js -o snaptrip/static/vendor/jquery-3.7.1.min.js
head -c 60 snaptrip/static/vendor/jquery-3.7.1.min.js; echo
```

Expected: starts with `/*! jQuery v3.7.1 |`.

- [ ] **Step 2: Add the `app` and `client` fixtures**

Append to `tests/conftest.py`:

```python
from helpers import write_config
from snaptrip import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(write_config(tmp_path), today=TODAY)


@pytest.fixture
def client(app):
    return app.test_client()
```

- [ ] **Step 3: Write the failing page tests**

`tests/test_pages.py`:

```python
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
```

- [ ] **Step 4: Run the tests to verify they fail**

Run: `uv run pytest tests/test_pages.py -v`
Expected: FAIL with `ImportError: cannot import name 'create_app' from 'snaptrip'`.

- [ ] **Step 5: Implement `create_app`**

Replace `snaptrip/__init__.py` with:

```python
"""snaptrip: a static site of Dopplr trips and the Flickr photos taken on them."""
import os
from pathlib import Path

from flask import Flask

from snaptrip.config import load_config
from snaptrip.export import load_trips
from snaptrip.stats import trip_distances


def create_app(config_path=None, today=None):
    config = load_config(Path(config_path or os.environ.get("SNAPTRIP_CONFIG", "snaptrip.toml")))
    trips = trip_distances(load_trips(config.export_dir, today=today), config.home_city)
    nick = config.nick or next((trip["nick"] for trip in trips if trip["nick"]), None)

    app = Flask(__name__)
    app.config.update(
        SNAPTRIP=config,
        FREEZER_DESTINATION=str(config.build_dir),
        FREEZER_RELATIVE_URLS=True,
    )
    app.extensions["snaptrip"] = {
        "trips": trips,
        "traveller": {"name": config.traveller_name, "nick": nick, "home_city": config.home_city},
    }

    from snaptrip import views
    views.register(app)
    return app
```

- [ ] **Step 6: Implement `snaptrip/views.py`**

```python
"""One function per page."""
from flask import current_app, render_template
from markupsafe import Markup

from snaptrip import stats, worldmap


def _trips():
    return current_app.extensions["snaptrip"]["trips"]


def _template_globals():
    return {"traveller": current_app.extensions["snaptrip"]["traveller"], "numbers": stats.NUMBERS}


def index():
    trips = _trips()
    return render_template("index.html", trips=trips, stats=stats.build_stats(trips, "front"))


def helvetica():
    trips = _trips()
    return render_template("helvetica.html", trips=trips, stats=stats.build_stats(trips, "helvetica"))


def _overview(statyear):
    trips = _trips()
    result = stats.build_stats(trips, "detail", statyear) if statyear else None
    if result is None:
        # No trips started that year (it only holds the end of a New Year
        # trip), so show every year, as the original's redirect did.
        result, statyear = stats.build_stats(trips, "detail"), None
    fills = {country["code"]: "#" + country["rgb_scaled"]
             for country in result["countries"].values() if "rgb_scaled" in country}
    return render_template("overview.html", trips=trips, stats=result, statyear=statyear,
                           worldmap=Markup(worldmap.render_svg(fills)))


def overview():
    return _overview(None)


def overview_year(year):
    return _overview(year)


def not_found(error):
    return render_template("error.html", error="There is no such page."), 404


def register(app):
    app.context_processor(_template_globals)
    app.add_url_rule("/", "index", index)
    app.add_url_rule("/helvetica/", "helvetica", helvetica)
    app.add_url_rule("/overview/", "overview", overview)
    app.add_url_rule("/overview/year/<int:year>/", "overview_year", overview_year)
    app.register_error_handler(404, not_found)
```

- [ ] **Step 7: Replace `snaptrip/templates/includes/header.html`**

```html
  <div id="header">
    <h1>snaptrip <span class="name">for {{ traveller.name }}</span></h1>
  </div>
```

- [ ] **Step 8: Replace `snaptrip/templates/index.html`**

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
        "http://www.w3.org/TR/html4/loose.dtd">
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>snaptrip - all {{ traveller.name }}'s trips</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style/core.css') }}" title="Main styles for this page" type="text/css" media="all">
  <script src="{{ url_for('static', filename='vendor/jquery-3.7.1.min.js') }}"></script>
  <script type="text/javascript">
    $(document).ready(function() {
      $("ul#trips li").hover(function() {
        $(this).css({ backgroundColor:"#def" });
        $(this).children().children("a").css({ color:"#47a" });
      }, function() {
        $(this).css({ backgroundColor:"#fff" });
        $(this).children().children("a").css({ color:"#69c" });
      });
      $("ul#trips li").click(function() {
        window.location.href = $(this).children().children("a").attr("href");
      });

      // if they're clickable, they should look clickable
      $("ul#trips li").css({ cursor:"pointer" });
    });

    function show_trips(type) {
      $("h3 span#type").text(type);

      if (type == "All") {
        $("li.future:last").attr("class", "future last");
        $("li.future").show();
        $("li.past").show();
      }

      if (type == "Future") {
        $("li.future:last").attr("class", "future");
        $("li.future").show();
        $("li.past").hide();
      }

      if (type == "Past") {
        $("li.future").hide();
        $("li.past").show();
      }

      return false;
    }
  </script>
</head>
<body>
  {% include "includes/header.html" %}

  <div id="content">
    <div id="main">

      <h3><span id="type">Past</span> trips for {{ traveller.name }}.</h3>

      {% if not trips %}
      <p>There are no trips in Dopplr to show.</p>
      {% endif %}

      <ul id="trips" class="dotted">
      {% for trip in trips | reverse %}
        <li class="{{ trip.status|lower }}"><span class="block" style="background:#{{ trip.city.rgb }}">&nbsp;</span>
          <span class="city">{{ trip.city.name }}</span>

          {% if trip.startdate.year == trip.finishdate.year %}
            {% if trip.startdate.month == trip.finishdate.month %}
              in <abbr>{{ trip.startdate.strftime("%B %Y") }}</abbr>
            {% else %}
              from <abbr>{{ trip.startdate.strftime("%B") }}</abbr>
                to <abbr>{{ trip.finishdate.strftime("%B %Y") }}</abbr>
            {% endif %}
          {% else %}
            from <abbr>{{ trip.startdate.strftime("%B %Y") }}</abbr>
              to <abbr>{{ trip.finishdate.strftime("%B %Y") }}</abbr>
          {% endif %}

          <span class="status" style="color:#ccc;">{% if trip.status != "Past" %}{{ trip.status }}{% endif %}</span>

          <span class="internal"><a href="{{ url_for('trip', trip_id=trip.id) }}">More on this trip</a></span>
        </li>
      {% endfor %}
      </ul>

    </div>

    <div id="side">

      <h3>Where?</h3>

    {% if stats.current %}
      <p>{{ traveller.name }} is currently on a trip to {{ stats.current }}.</p>
    {% endif %}

    {% if stats.trips %}
      {% set top_city = stats.cities[stats.ordered.cities[0]] %}

      <p>{{ traveller.name }} has been on trips in {% if numbers[stats.countries|length] %}{{ numbers[stats.countries|length] }}{% else %}{{ stats.countries|length }}{% endif %} countries, spending the most time in {{ stats.countries[stats.ordered.countries[0]].inline }}.</p>

      <p>{% if stats.ordered.countries[0] == top_city.country %}
           Within that country, they've
           spent most time in {{ stats.ordered.cities[0] }},
           with a total time there of {{ top_city.duration }}
           days, during {% if numbers[top_city.trips] %}{{ numbers[top_city.trips] }}{% else %}{{ top_city.trips }}{% endif %} trip{% if top_city.trips != 1 %}s{% endif %}.
         {% else %}
           However, the city they've
           spent most time in is {{ stats.ordered.cities[0] }},
           in {{ stats.countries[top_city.country].inline }},
           with a total time there of {{ top_city.duration }} days, during {% if numbers[top_city.trips] %}{{ numbers[top_city.trips] }}{% else %}{{ top_city.trips }}{% endif %} trip{% if top_city.trips != 1 %}s{% endif %}.
         {% endif %}</p>

      <h3>When?</h3>

      <p>They've added trips back to {{ stats.ordered.years[-1] }}, with the most trips in {{ stats.ordered.years_by_trip[0] }}: a total of {{ stats.years[stats.ordered.years_by_trip[0]].duration }} days.</p>

      {% if stats.future %}
      <p id="trip_selector">Show
        <a href="#" onclick="javascript: return show_trips('Future');">{{ stats.future }} future trips</a>,
        <span style="background:#def;">{{ trips|length - stats.future }} past trips</span>, or
        <a href="#" onclick="javascript: return show_trips('All');">all {{ trips|length }} trips</a>.</p>

      <p>(The statistics shown here only cover past trips.)</p>
      {% endif %}

      <h3>More?</h3>

      <p>You can see more information about {{ traveller.name }}'s trips on their <a href="{{ url_for('overview') }}">overview</a> pages.</p>

    {% else %}
      <p>According to Dopplr, nowhere.</p>
    {% endif %}

      <div id="ee"><a href="{{ url_for('helvetica') }}">&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;?</a></div>
    </div>
  </div>
</body>
</html>
```

This template links to `url_for('trip', …)`, which doesn't exist until Task 11. Register a temporary stub endpoint so this task's tests pass. Add to `register()` in `views.py`, after the overview rules:

```python
    app.add_url_rule("/trip/<int:trip_id>/", "trip", lambda trip_id: ("", 404))
```

Task 11 replaces it.

- [ ] **Step 9: Replace `snaptrip/templates/helvetica.html`**

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
        "http://www.w3.org/TR/html4/loose.dtd">
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>snaptrip - all {{ traveller.name }}'s trips</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style/core.css') }}" title="Main styles for this page" type="text/css" media="all">
  <style type="text/css">
    div#wrapper {
      margin: 10px;
      padding: 0px;
    }

    div.city {
      font: 64px "Helvetica Neue", Helvetica, Arial, sans-serif;
      letter-spacing: -0.05em;
      line-height: 48px;
    }

    span.city {
      font: 64px "Helvetica Neue", Helvetica, Arial, sans-serif;
      letter-spacing: -0.05em;
      line-height: 48px;
      display:block;
      float:left;
    }

    span.details {
      display:block;
      float:left;
      padding-top:18px;
      padding-left:5px;
    }

    div.info {
      display:none;
    }

    a {
      color: #666;
    }

    a:hover {
      color: #fff;
      background: #666;
    }
  </style>

  <script src="{{ url_for('static', filename='vendor/jquery-3.7.1.min.js') }}"></script>
  <script type="text/javascript">
    function showinfo(id) {
      $("#cities .info").not('div#'+id).slideUp("fast");
      $('div#'+id).slideToggle('fast');
      return false;
    }
  </script>
</head>

<body>
  <div id="wrapper">
    <div class='city'>Cities for {{ traveller.name }}:</div>

    {% if not trips %}
    <p>There are no trips in Dopplr to show.</p>
    {% endif %}

    <ul id="cities" class="">
    {% for city in stats.ordered.cities %}
      {% set info = stats.cities[city] %}
      <li class="{{ info.code }}">
          <span class="city" style="color:#{{ info.rgb }};">{{ city }}</span>
          <span class="details">
          {% if info.trips == 1 %}
            <a href="{{ url_for('trip', trip_id=info.trip_list[0].id) }}">{% else %}
            <a href="#" onclick="javascript:return showinfo('city-{{ info.id }}')">{% endif %}
            {{ info.trips }} trip{% if info.trips != 1 %}s{% endif %}<br>
          {{ info.duration }} day{% if info.duration != 1 %}s{% endif %}</a>
          </span><br style="clear:both;">

          <div class="info" id="city-{{ info.id }}">
            {% for trip in info.trip_list | reverse %}
              <a href="{{ url_for('trip', trip_id=trip.id) }}">{{ trip.startdate.strftime("%B %Y") }}</a>{% if not loop.last %},{% endif %}
            {% endfor %}</div>
       </li>
    {% endfor %}
    </ul>

  </div>
</body>
</html>
```

(Element ids gain a `city-` prefix because woeids are numeric, and an id starting with a digit isn't a valid CSS selector.)

- [ ] **Step 10: Replace `snaptrip/templates/overview.html`**

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
        "http://www.w3.org/TR/html4/loose.dtd">
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>snaptrip - trip overview.</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style/core.css') }}" title="Main styles for this page" type="text/css" media="all">
  <script src="{{ url_for('static', filename='vendor/jquery-3.7.1.min.js') }}"></script>
  <script type="text/javascript">
    $(document).ready(function() {
      /* equalise columns */
      if ($('div#when').height() > $('div#countries-visited').height()) {
        $('br#equalise').show();
      }

      /* cities list */
      $("ul.cities li").hover(function() {
        $(this).css({ backgroundColor:"#def" });
        $("ul#countries li#"+$(this).attr('class')).css({ backgroundColor:"#def" });
      }, function() {
        $(this).css({ backgroundColor:"#fff" });
        $("ul#countries li#"+$(this).attr('class')).css({ backgroundColor:"#fff" });
      });
      $("li").click(function() {
        $(this).children('div.city_details').toggle();
      });

      // if they're clickable, they should look clickable
      $("ul.cities li").css({ cursor:"pointer" });

      /* countries list */
      $("ul#countries li").hover(function() {
        $(this).css({ backgroundColor:"#def" });
        $("ul.cities li."+$(this).attr('id')).css({ backgroundColor:"#def" });
      }, function() {
        $(this).css({ backgroundColor:"#fff" });
        $("ul.cities li."+$(this).attr('id')).css({ backgroundColor:"#fff" });
      });
    });

    function showall() {
      $('ul#citiesplus').slideDown('fast');
      $('a#cities_info').hide();
      return false;
    }
  </script>

  {% if stats.trips %}
  <style type="text/css">
    div.year_odd div.bar {
      background:#{{ stats.rgb }};
    }
    div.year_even div.bar-inv {
      background:#{{ stats.rgb }};
    }
    div.year_even div.bar {
      background:#ccc;
    }
    div.year_odd div.bar-inv {
      background:#ccc;
    }
  </style>
  {% endif %}
</head>
<body>
  {% include "includes/header.html" %}

  <div id="content">
    <div id="main" class="stats wide">

      <h3>Trip overview for {{ traveller.name }}.</h3>

      {% if not stats.trips %}
      <p>There are no past trips to show.</p>
      {% else %}

      <div id="countries-visited" class="twoasymcol-left">Countries visited.
        <div class="map">{{ worldmap }}</div>
      </div>

      <div id="when" class="twoasymcol-right">When.<br><br>

      {% if statyear %}
        In {{ statyear }}, {{ stats.years[statyear].trips }} trips over {{ stats.years[statyear].duration }} days, including {{ stats.years[statyear].distance }} kilometres of travel.<br><br>

        <a href="{{ url_for('overview') }}" class="switch">All</a> |

        {% for year in stats.ordered.years %}
          {% if year == statyear %}
            <b class="switch">{{ year }}</b>{% if not loop.last %} | {% endif %}
          {% else %}
            <a href="{{ url_for('overview_year', year=year) }}" class="switch">{{ year }}</a> {% if not loop.last %} | {% endif %}
          {% endif %}
        {% endfor %}
      {% else %}

        {% for year in stats.ordered.years %}
          <div class="trips_by_year {{ loop.cycle('year_odd', 'year_even') }}" style="position:relative; height:45px;">
            <div style="position:absolute; top:0px; left:0px; height:16px; line-height:16px;"><a href="{{ url_for('overview_year', year=year) }}">{{ year }}</a></div>
            <div class="bar" style="position:absolute; top:0px; left:40px; width: {{ stats.years[year].trips_scaled }}px; height:12px;"></div>
              <div style="position:absolute; top:0px; right:0px; " class="switch">{{ stats.years[year].trips }} trip{% if stats.years[year].trips != 1 %}s{% endif %}</div>
            <div class="bar-inv" style="position:absolute; top:13px; left:40px; width: {{ stats.years[year].duration_scaled }}px; height:12px;"></div>
              <div style="position:absolute; top:12px; right:0px; " class="switch">{{ stats.years[year].duration }} day{% if stats.years[year].duration != 1 %}s{% endif %}</div>
            <div class="bar" style="position:absolute; top:26px; left:40px; width: {{ stats.years[year].dist_scaled }}px; height:12px;"></div>
              <div style="position:absolute; top:25px; right:0px; " class="switch">{{ stats.years[year].distance }} km</div>
          </div>
        {% endfor %}
      {% endif %}
      </div>

      <br id="equalise" clear="both" style="display:none;">

      <div class="twoasymcol-right">Trips by type.<br><br>

      <table cellpadding="0" cellspacing="0" border="0" width="340">
      {% for type in stats.ordered.types %}
        {% set icon = {'cycle': 'bicycle'}.get(type, type) %}
        <tr>
          <td><img src="{{ url_for('static', filename='images/' ~ icon ~ '.png') }}" width="15" height="15" style="margin:0px 5px 5px 0px;" alt="Trips by {{ type }}"></td>
          <td><div style="background:#{{ stats.rgb }}; display:block; width:{{ stats.types[type].scaled }}px; height:15px; margin-bottom:5px; color:#fff;" title="{{ stats.types[type].distance }} km"></div></td>
          <td class="switch" width="70px" align="right">{{ stats.types[type].journeys }} journeys</td>
        </tr>
      {% endfor %}
      </table></div>

        <div class="br"></div>

      <div class="twosymcol-left">Countries visited.<br>

        <ul id="countries" class="dotted small">
        {% for country in stats.ordered.countries %}
          <li id="{{ stats.countries[country].code }}"><span class="block" style="background:#{{ stats.countries[country].rgb_scaled }}">&nbsp;</span>
              <span class="country">{{ stats.countries[country].display }}</span>
              <span class="details">
                {{ stats.countries[country].trips }} trip{% if stats.countries[country].trips != 1 %}s{% endif %},
                {{ stats.countries[country].duration }} day{% if stats.countries[country].duration != 1 %}s{% endif %}
              </span><br>
           </li>
        {% endfor %}
        </ul>

        <p class="switch">{{ stats.ordered.countries|length }} {% if stats.countries|length == 1 %}country{% else %}countries{% endif %} visited during {{ stats.trips }} trip{% if stats.trips != 1 %}s{% endif %}.</p>

      </div>

      <div class="twosymcol-right">Cities visited.<br>

        <ul id="cities" class="cities dotted small" style="margin-bottom:0px;">
        {% for city in stats.ordered.cities %}
          {% if stats.ordered.countries|length+1 == loop.index and not statyear %}
        </ul><ul id="citiesplus" class="cities dotted small hidden" style="margin-top:0px;">
          {% endif %}

          <li class="{{ stats.cities[city].code }}">
              <span class="block" style="background:#{{ stats.cities[city].rgb }}; display:block;">&nbsp;</span>
              <span class="city">{{ city }}</span>
              <span class="details">
              {{ stats.cities[city].trips }} trip{% if stats.cities[city].trips != 1 %}s{% endif %},
              {{ stats.cities[city].duration }} day{% if stats.cities[city].duration != 1 %}s{% endif %}
              </span><br>

              <div class="city_details" id="city-{{ stats.cities[city].id }}">
                {% for trip in stats.cities[city].trip_list | reverse %}
                  <span class="city"><a href="{{ url_for('trip', trip_id=trip.id) }}">{{ trip.startdate.strftime("%B %Y") }}</a></span>
                  <span class="details">{{ trip.duration }} day{% if trip.duration != 1 %}s{% endif %}</span><br>
                {% endfor %}</div>
           </li>
        {% endfor %}
        </ul>

        <p id="showall" class="switch">{{ stats.cities|length }} {% if stats.cities|length == 1 %}city{% else %}cities{% endif %} visited during {{ stats.trips }} trip{% if stats.trips != 1 %}s{% endif %}.
          {% if stats.cities|length > stats.countries|length and not statyear %}<a id="cities_info" href="#" onclick="javascript:return showall()">Show all?</a>{% endif %}</p>

      </div>

      <div class="br"></div>

      {% endif %}

      <div class="wide_nav">
        <span class="left"><a href="{{ url_for('index') }}">&larr; Return to the listing of all trips</a>.</span>
      </div>

    </div>
  </div>
</body>
</html>
```

- [ ] **Step 11: Replace `snaptrip/templates/error.html`**

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
        "http://www.w3.org/TR/html4/loose.dtd">
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>snaptrip - error</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style/core.css') }}" title="core" type="text/css" media="all">
</head>
<body>
  {% include "includes/header.html" %}

  <div id="content">
    <div id="main">
      <h2>An error occurred.</h2>

      <p style="color:red">{{ error }}</p>

      <p><a href="{{ url_for('index') }}">&larr; Return to the listing of all trips</a>.</p>
    </div>

    <div id="side">
      <h2>&nbsp;</h2>
    </div>
  </div>
</body>
</html>
```

- [ ] **Step 12: Run the tests to verify they pass**

Run: `uv run pytest tests/test_pages.py -v`
Expected: all passed.

- [ ] **Step 13: Look at the pages in a browser**

The demo config arrives in Task 12, so write a throwaway config pointing at the fixture:

```bash
CONFIG=$(uv run python -c "import sys, tempfile; sys.path.insert(0, 'tests'); from pathlib import Path; from helpers import write_config; print(write_config(Path(tempfile.mkdtemp())))")
SNAPTRIP_CONFIG="$CONFIG" uv run flask --app snaptrip run --debug
```

Open `http://127.0.0.1:5000/`, `/helvetica/` and `/overview/`. Check that the layout matches the 2008 look, the hover highlights work, and the world map shades Australia most strongly. Stop the server with Ctrl-C.

- [ ] **Step 14: Commit**

```bash
git add snaptrip tests/conftest.py tests/test_pages.py
git commit -m "Serve index, Helvetica and overview pages from Flask"
```

---

### Task 11: Trip page with photos and Leaflet map

**Files:**
- Modify: `snaptrip/views.py`, `snaptrip/templates/trip.html`
- Create: `snaptrip/static/vendor/leaflet/leaflet.js`, `snaptrip/static/vendor/leaflet/leaflet.css`, `tests/test_trip_page.py`

**Interfaces:**
- Consumes: `flickr.load_cache`, `flickr.photos_for_trip`, `stats.links_for_trip`, `Config.cache_dir`, `Config.tile_url`, `Config.attribution`.
- Produces: endpoint `trip` (`/trip/<int:trip_id>/`); 404 for unknown ids.

- [ ] **Step 1: Vendor Leaflet**

```bash
mkdir -p snaptrip/static/vendor/leaflet
curl -fsSL https://unpkg.com/leaflet@1.9.4/dist/leaflet.js -o snaptrip/static/vendor/leaflet/leaflet.js
curl -fsSL https://unpkg.com/leaflet@1.9.4/dist/leaflet.css -o snaptrip/static/vendor/leaflet/leaflet.css
head -c 80 snaptrip/static/vendor/leaflet/leaflet.js; echo
```

Expected: the header names Leaflet 1.9.4. The map uses circle markers only, so Leaflet's marker images aren't needed.

- [ ] **Step 2: Write the failing tests**

`tests/test_trip_page.py`:

```python
import json

from snaptrip import flickr

NSID = "48600109393@N01"


def text(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def write_cache(app, trip_id, tagged=(), dated=()):
    path = flickr.cache_path(app.config["SNAPTRIP"].cache_dir, trip_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fetched_at": "2026-10-02T12:00:00",
                                "tagged": list(tagged), "dated": list(dated)}))


def photo(photo_id, title="A photo", lat=0, lon=0, accuracy=0):
    return {"id": photo_id, "owner": NSID, "title": title, "datetaken": "2007-08-29 10:00:00",
            "latitude": lat, "longitude": lon, "accuracy": accuracy,
            "url_sq": f"https://live.staticflickr.com/1/{photo_id}_s.jpg"}


def test_trip_page_basics(client):
    page = text(client.get("/trip/101/"))
    assert "A trip to Boston, United States." in page
    assert "Mostly in New Hampshire, but I flew in and out of Boston." in page
    assert "No photos fetched yet" in page
    assert "vendor/leaflet/leaflet.js" in page
    assert "tile.openstreetmap.org" in page
    assert "maps.google" not in page and "google.com/jsapi" not in page


def test_future_trip_has_no_photos_section(client):
    page = text(client.get("/trip/112/"))
    assert "hasn't happened yet" in page
    assert "No photos fetched yet" not in page


def test_unknown_trip_is_404(client):
    assert client.get("/trip/999/").status_code == 404


def test_photos_are_shown_with_tag_outline_and_pins(app, client):
    write_cache(app, 101,
                tagged=[photo("1", lat=42.36, lon=-71.06, accuracy=16)],
                dated=[photo("1", lat=42.36, lon=-71.06, accuracy=16), photo("2")])
    page = text(client.get("/trip/101/"))
    assert f'href="https://www.flickr.com/photos/{NSID}/1/"' in page
    assert 'src="https://live.staticflickr.com/1/1_s.jpg"' in page
    assert 'class="dopplr"' in page
    assert page.count("centermap(") == 2  # one pin link + the function definition
    assert "Showing all 2 public photos" in page
    assert "L.circleMarker([42.36, -71.06]" in page


def test_trip_with_cache_but_no_photos(app, client):
    write_cache(app, 101)
    assert "No Flickr photos found for this trip." in text(client.get("/trip/101/"))


def test_titles_with_quotes_and_markup_are_escaped(app, client):
    write_cache(app, 101, dated=[photo("1", title="It's \"quoted\" <b>&</b>")])
    page = text(client.get("/trip/101/"))
    assert "<b>&</b>" not in page
    assert "It&#39;s &#34;quoted&#34; &lt;b&gt;&amp;&lt;/b&gt;" in page


def test_more_trips_links(client):
    page = text(client.get("/trip/102/"))
    assert 'href="/trip/101/">Boston</a>' in page
    assert 'href="/trip/103/">Lyon</a>' in page
    assert 'href="/trip/109/"' in page   # next trip to Paris
    assert "View this trip at Dopplr" in page


def test_first_trip_has_a_next_link(client):
    assert 'href="/trip/102/">Paris</a>' in text(client.get("/trip/101/"))
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `uv run pytest tests/test_trip_page.py -v`
Expected: FAIL. The stub endpoint returns 404 for `/trip/101/`.

- [ ] **Step 4: Implement the trip view**

In `snaptrip/views.py`, change the imports to:

```python
from flask import abort, current_app, render_template
from markupsafe import Markup

from snaptrip import flickr, stats, worldmap
```

Add this function after `overview_year`:

```python
def trip(trip_id):
    trips = _trips()
    found = next((t for t in trips if t["id"] == trip_id), None)
    if found is None:
        abort(404)
    config = current_app.config["SNAPTRIP"]
    photos = None
    if found["status"] != "Future":
        photos = flickr.photos_for_trip(trip_id, flickr.load_cache(config.cache_dir))
    return render_template("trip.html", trip=found, photos=photos,
                           links=stats.links_for_trip(trips, trip_id),
                           map_config={"tile_url": config.tile_url, "attribution": config.attribution})
```

In `register()`, replace the stub line with:

```python
    app.add_url_rule("/trip/<int:trip_id>/", "trip", trip)
```

- [ ] **Step 5: Replace `snaptrip/templates/trip.html`**

```html
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN"
        "http://www.w3.org/TR/html4/loose.dtd">
<html lang="en">
<head>
  <meta http-equiv="content-type" content="text/html; charset=utf-8">
  <title>snaptrip - a trip, 'to {{ trip.city.name }} in {{ trip.startdate.strftime("%B %Y") }}', on Dopplr</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style/core.css') }}" title="Main styles for this page" type="text/css" media="all">
  <link rel="stylesheet" href="{{ url_for('static', filename='vendor/leaflet/leaflet.css') }}" type="text/css">
  <style type="text/css">
    div#photos span.image a.img img.dopplr {
      border:2px solid #{{ trip.city.rgb }};
    }
  </style>
  <script src="{{ url_for('static', filename='vendor/leaflet/leaflet.js') }}"></script>
</head>
<body>
  {% include "includes/header.html" %}

  <div id="content">
    <div id="main" class="trip">
      <h2>A trip to {{ trip.city.name }}, {{ trip.city.country }}.</h2>

      {% if trip.notes %}
        {% for paragraph in trip.notes.split("\n\n") %}
      <p class="notes">{{ paragraph }}</p>
        {% endfor %}
      {% endif %}

      <div id="map" style="width:500px; height:188px; border: 2px solid #{{ trip.city.rgb }};"></div>

    {% if trip.status == "Future" %}
      <p>This trip hasn't happened yet, so there are no Flickr photos.</p>

    {% elif photos is none %}
      <p>No photos fetched yet &mdash; run <code>flask --app snaptrip fetch-photos</code>.</p>

    {% elif photos.total %}
      <h3 class="photos">Flickr photos from this trip.</h3>
      <div id="photos">
        {% for photo in photos.photo %}
          <span class="image">
            <a href="{{ photo.page_url }}" class="img"><img src="{{ photo.url_sq }}" width="75" height="75" alt="{{ photo.title }}"{% if photo.dopplr %} class="dopplr"{% endif %} title="View '{{ photo.title }}' at Flickr." id="photo-{{ photo.id }}"></a>
            {% if photo.geo %}<span class="geo"><a href="#" onclick="return centermap({{ photo.latitude }}, {{ photo.longitude }})" title="This photo has a location."><img src="{{ url_for('static', filename='images/pushpin-whitesmall.png') }}" class="pin" alt=""></a></span>{% endif %}
          </span>
        {% endfor %}

        <br style="clear:both;">

        <p id="phototext">Showing all {{ photos.total }} public photo{% if photos.total != 1 %}s{% endif %}:
          {{ photos.tagtotal }} with the machine tag 'dopplr:trip={{ trip.id }}' (outlined),
          and {{ photos.totag }} more taken between {{ trip.startdate.day }} {{ trip.startdate.strftime("%B %Y") }}
          and {{ trip.finishdate.day }} {{ trip.finishdate.strftime("%B %Y") }}.</p>

        <p id="geotag">{% if photos.geototal == 0 %}None{% elif photos.geototal == photos.total %}All{% else %}{{ photos.geototal }}{% endif %}
          of these photos {% if photos.geototal == 1 %}is{% else %}are{% endif %} tagged with {% if photos.geototal == 1 %}its{% else %}their{% endif %} location in Flickr.</p>
      </div>

    {% else %}
      <h3>No Flickr photos found for this trip.</h3>
    {% endif %}

      <div class="trip_nav">
        <span class="left"><a href="{{ url_for('index') }}">&larr; Back to all trips.</a></span>
        <span class="right"><a href="{{ trip.url }}">View this trip at Dopplr. &rarr;</a></span>
      </div>

    </div>

    <div id="side">
      <h3>About these photos.</h3>

      <p>These are public photos from Flickr, found in two ways:</p>

      <ul class="trip">
        <li>Using a machine tag for the trip, <code>dopplr:trip={{ trip.id }}</code> (outlined)</li>
        <li>Searching on date taken</li>
      </ul>

      <p>Photos with a pin have a location; click the pin to show it on the map.</p>

      <h3>More trips.</h3>

      <p>{% if links.prev %}
        Their previous trip
        {% if links.prev.status == "Past" %}was{% else %}is{% endif %}
        to <a href="{{ url_for('trip', trip_id=links.prev.id) }}">{{ links.prev.city }}</a>{% if not links.next %}.{% else %}
        and their next trip
        {% if links.next.status == "Past" %}was{% else %}is{% endif %}
        to <a href="{{ url_for('trip', trip_id=links.next.id) }}">{{ links.next.city }}</a>.{% endif %}
      {% elif links.next %}
        Their next trip {% if links.next.status == "Past" %}was{% else %}is{% endif %}
        to <a href="{{ url_for('trip', trip_id=links.next.id) }}">{{ links.next.city }}</a>.
      {% else %}
        This is the only trip listed in Dopplr.
      {% endif %}</p>

      {% if links.city_prev or links.city_next %}
      <p>{% if links.city_prev %}<a href="{{ url_for('trip', trip_id=links.city_prev.id) }}">Previous trip to {{ trip.city.name }}</a>.{% endif %}
         {% if links.city_next %}<a href="{{ url_for('trip', trip_id=links.city_next.id) }}">Next trip to {{ trip.city.name }}</a>.{% endif %}</p>
      {% endif %}
    </div>
  </div>

  <script type="text/javascript">
    var map = L.map("map").setView([{{ trip.city.latitude|tojson }}, {{ trip.city.longitude|tojson }}], 4);
    L.tileLayer({{ map_config.tile_url|tojson }}, {
      attribution: {{ map_config.attribution|tojson }},
      maxZoom: 18
    }).addTo(map);

    var origin = [{{ trip.origin.latitude|tojson }}, {{ trip.origin.longitude|tojson }}];
    var destination = [{{ trip.city.latitude|tojson }}, {{ trip.city.longitude|tojson }}];
    L.polyline([origin, destination], { color: "#{{ trip.city.rgb }}", weight: 1, opacity: 1 }).addTo(map);
    L.circleMarker(origin, { radius: 4, color: "#393", fillColor: "#3c3", fillOpacity: 1, weight: 1 }).addTo(map);
  {% if photos %}{% for photo in photos.photo if photo.accurate %}
    L.circleMarker([{{ photo.latitude|tojson }}, {{ photo.longitude|tojson }}], { radius: 3, color: "#666", fillColor: "#fff", fillOpacity: 1, weight: 1 }).addTo(map);
  {% endfor %}{% endif %}
    // add the destination last to put it on top
    L.circleMarker(destination, { radius: 5, color: "#933", fillColor: "#e33", fillOpacity: 1, weight: 1 }).addTo(map);

    function centermap(latitude, longitude) {
      map.panTo([latitude, longitude]);
      return false;
    }
  </script>
</body>
</html>
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `uv run pytest tests/test_trip_page.py tests/test_pages.py -v`
Expected: all passed.

- [ ] **Step 7: Commit**

```bash
git add snaptrip tests/test_trip_page.py
git commit -m "Add trip pages with Flickr photos and a Leaflet map"
```

---

### Task 12: CLI commands, demo config and README

**Files:**
- Create: `snaptrip/cli.py`, `snaptrip.example.toml`, `tests/test_cli.py`
- Modify: `snaptrip/__init__.py`, `README.md`

**Interfaces:**
- Consumes: `create_app`, `flickr.resolve_nsid`, `flickr.fetch_all`, `stats.build_stats`.
- Produces: `snaptrip.cli.register(app)` (adds `fetch-photos` and `freeze`), `snaptrip.cli.make_freezer(app) -> flask_frozen.Freezer`.

- [ ] **Step 1: Write the failing tests**

`tests/test_cli.py`:

```python
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from snaptrip import flickr

NSID = "48600109393@N01"


class FakeFlickr:
    def __init__(self, fail_trip=None):
        self.fail_trip = fail_trip

    def __call__(self, url, params):
        if params.get("machine_tags") == f"dopplr:trip={self.fail_trip}":
            return {"stat": "fail", "message": "Service currently unavailable"}
        return {"stat": "ok", "photos": {"page": 1, "pages": 1, "photo": []}}


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


def test_fetch_photos_needs_an_api_key(runner, monkeypatch):
    monkeypatch.delenv("FLICKR_API_KEY", raising=False)
    result = runner.invoke(args=["fetch-photos"])
    assert result.exit_code != 0
    assert "FLICKR_API_KEY" in result.output


def test_fetch_photos_caches_past_trips_only(app, runner, monkeypatch):
    monkeypatch.setenv("FLICKR_API_KEY", "key")
    monkeypatch.setattr(flickr, "requests_get", FakeFlickr())
    result = runner.invoke(args=["fetch-photos"])
    assert result.exit_code == 0, result.output
    cached = sorted(flickr.load_cache(app.config["SNAPTRIP"].cache_dir))
    assert cached == list(range(101, 112))   # not the future trip 112


def test_fetch_photos_reports_failures_and_exits_non_zero(app, runner, monkeypatch):
    monkeypatch.setenv("FLICKR_API_KEY", "key")
    monkeypatch.setattr(flickr, "requests_get", FakeFlickr(fail_trip=104))
    result = runner.invoke(args=["fetch-photos"])
    assert result.exit_code == 1
    assert "104" in result.output
    assert 104 not in flickr.load_cache(app.config["SNAPTRIP"].cache_dir)


def test_fetch_photos_single_trip_always_refetches(app, runner, monkeypatch):
    monkeypatch.setenv("FLICKR_API_KEY", "key")
    calls = []

    def fake(url, params):
        calls.append(params)
        return {"stat": "ok", "photos": {"page": 1, "pages": 1, "photo": []}}

    monkeypatch.setattr(flickr, "requests_get", fake)
    assert runner.invoke(args=["fetch-photos", "--trip", "101"]).exit_code == 0
    assert runner.invoke(args=["fetch-photos", "--trip", "101"]).exit_code == 0
    assert len(calls) == 4


def test_fetch_photos_unknown_trip(runner, monkeypatch):
    monkeypatch.setenv("FLICKR_API_KEY", "key")
    result = runner.invoke(args=["fetch-photos", "--trip", "999"])
    assert result.exit_code != 0
    assert "999" in result.output


def internal_links(html):
    for url in re.findall(r'(?:href|src)="([^"]+)"', html):
        if url.startswith(("http:", "https:", "#", "javascript:", "mailto:")):
            continue
        yield url


def test_freeze_writes_every_page_with_relative_links_that_resolve(app, runner):
    result = runner.invoke(args=["freeze"])
    assert result.exit_code == 0, result.output
    build = Path(app.config["SNAPTRIP"].build_dir)

    expected = ["index.html", "helvetica/index.html", "overview/index.html",
                "overview/year/2011/index.html", "static/style/core.css",
                "static/vendor/leaflet/leaflet.js"]
    expected += [f"trip/{trip_id}/index.html" for trip_id in range(101, 113)]
    expected += [f"overview/year/{year}/index.html" for year in (2007, 2008, 2009, 2010, 2013)]
    for name in expected:
        assert (build / name).is_file(), name

    for page in build.rglob("*.html"):
        for url in internal_links(page.read_text()):
            assert not url.startswith("/"), f"{page}: absolute link {url}"
            target = (page.parent / unquote(urlsplit(url).path)).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.is_file(), f"{page}: broken link {url}"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL. The commands don't exist yet (`No such command 'fetch-photos'`).

- [ ] **Step 3: Implement `snaptrip/cli.py`**

```python
"""Command-line commands: fetch-photos and freeze."""
import os

import click
from flask import current_app
from flask_frozen import Freezer

from snaptrip import flickr, stats


def make_freezer(app):
    freezer = Freezer(app)
    trips = app.extensions["snaptrip"]["trips"]

    @freezer.register_generator
    def trip():
        for each in trips:
            yield {"trip_id": each["id"]}

    @freezer.register_generator
    def overview_year():
        for year in stats.build_stats(trips, "detail")["ordered"]["years"]:
            yield {"year": year}

    return freezer


@click.command("fetch-photos")
@click.option("--refresh", is_flag=True, help="Re-fetch trips that are already cached.")
@click.option("--trip", "trip_id", type=int, help="Fetch (or re-fetch) just this trip.")
def fetch_photos(refresh, trip_id):
    """Fetch public Flickr photos for each past trip into the cache."""
    api_key = os.environ.get("FLICKR_API_KEY")
    if not api_key:
        raise click.ClickException(
            "FLICKR_API_KEY is not set; get a key at https://www.flickr.com/services/apps/create/")
    config = current_app.config["SNAPTRIP"]
    if not config.flickr_user:
        raise click.ClickException("flickr.user is not set in snaptrip.toml")

    trips = [t for t in current_app.extensions["snaptrip"]["trips"] if t["status"] != "Future"]
    if trip_id is not None:
        trips = [t for t in trips if t["id"] == trip_id]
        if not trips:
            raise click.ClickException(f"no past trip with id {trip_id}")
        refresh = True

    try:
        nsid = flickr.resolve_nsid(config.flickr_user, api_key, config.cache_dir,
                                   http_get=flickr.requests_get)
    except (flickr.FlickrError, OSError, ValueError) as error:
        raise click.ClickException(f"could not look up Flickr user {config.flickr_user}: {error}")

    failures = flickr.fetch_all(trips, api_key, nsid, config.cache_dir,
                                http_get=flickr.requests_get, refresh=refresh, report=click.echo)
    if failures:
        click.echo(f"{len(failures)} trip(s) failed: {', '.join(str(i) for i, _ in failures)}. "
                   "Run fetch-photos again to retry them.")
        raise SystemExit(1)


@click.command("freeze")
def freeze():
    """Write the static site to the build directory."""
    make_freezer(current_app._get_current_object()).freeze()
    click.echo(f"Wrote {current_app.config['FREEZER_DESTINATION']}")


def register(app):
    app.cli.add_command(fetch_photos)
    app.cli.add_command(freeze)
```

`http_get=flickr.requests_get` is looked up at call time so tests can monkeypatch it.

- [ ] **Step 4: Register the commands in `create_app`**

In `snaptrip/__init__.py`, replace:

```python
    from snaptrip import views
    views.register(app)
    return app
```

with:

```python
    from snaptrip import cli, views
    views.register(app)
    cli.register(app)
    return app
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_cli.py -v`
Expected: all passed.

If `test_freeze_…` fails on links, read the message. An absolute link means a template has a hard-coded `/…` path, so switch it to `url_for`. A broken link means a page that should exist wasn't frozen.

- [ ] **Step 6: Create `snaptrip.example.toml`**

```toml
# Copy to snaptrip.toml and edit. Paths are relative to this file.
# As shipped, this points at the test fixture so you can try snaptrip
# without an export of your own.

export_dir = "tests/fixtures/export"   # your Dopplr export, e.g. "data"
cache_dir = "cache"
build_dir = "build"

[traveller]
name = "Test Traveller"
# nick = "tester"          # optional; read from the export's trip URLs

# Dopplr exports have no home city, and trip distances need one.
[traveller.home_city]
name = "London"
country = "United Kingdom"
country_code = "GB"
latitude = 51.5084
longitude = -0.125533
rgb = "59ead8"

[flickr]
# A Flickr username or NSID. The API key comes from $FLICKR_API_KEY.
user = "48600109393@N01"

[map]
# Any XYZ tile server. Respect its usage policy and keep the attribution.
tile_url = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
attribution = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
```

- [ ] **Step 7: Replace `README.md`**

````markdown
# snaptrip

snaptrip shows your Dopplr trips alongside the Flickr photos you took on
them. It started in 2008 as a Google App Engine app built on the Dopplr API;
Dopplr closed in 2010, so it now builds a static site from a Dopplr data export.

## Try it

```bash
uv sync
cp snaptrip.example.toml snaptrip.toml   # points at a sample export
uv run flask --app snaptrip run --debug  # http://127.0.0.1:5000/
```

## Use your own export

1. Put your Dopplr export (the folder with `full_data.json` and `trips.ics`)
   somewhere, e.g. `data/`. It is ignored by git.
2. Edit `snaptrip.toml`: `export_dir`, your name, your home city, and your
   Flickr username or NSID.
3. Get a Flickr API key at <https://www.flickr.com/services/apps/create/> and
   fetch photos (public photos only):

   ```bash
   export FLICKR_API_KEY=...
   uv run flask --app snaptrip fetch-photos            # skips trips already fetched
   uv run flask --app snaptrip fetch-photos --refresh  # re-fetch everything
   uv run flask --app snaptrip fetch-photos --trip 4765
   ```

4. Preview with `flask --app snaptrip run --debug`, then build:

   ```bash
   uv run flask --app snaptrip freeze   # writes build/
   ```

   `build/` uses relative links, so it can be hosted anywhere, including a
   sub-path.

## Development

```bash
uv run pytest
```

The stats code is a port of the original; `tests/golden/` explains how it is
checked against the original Python 2 code.

Map data: © OpenStreetMap contributors. Country outlines: Natural Earth.
````

- [ ] **Step 8: Try the demo config**

```bash
cp snaptrip.example.toml snaptrip.toml
uv run flask --app snaptrip freeze && ls build build/trip | head
uv run python -m http.server -d build 8000
```

Open `http://127.0.0.1:8000/`. Click through to a trip page and an overview year, then stop the server. `snaptrip.toml` is ignored by git, so it isn't committed.

- [ ] **Step 9: Run the whole suite**

Run: `uv run pytest -q`
Expected: all passed.

- [ ] **Step 10: Commit**

```bash
git add snaptrip/cli.py snaptrip/__init__.py snaptrip.example.toml README.md tests/test_cli.py
git commit -m "Add fetch-photos and freeze commands, demo config and README"
```

---

### Task 13: Real export run-through

This task is done with Paul. It needs his export in `data/` and a new Flickr API key (the old keys are disabled). Nothing in `data/`, `cache/`, `build/` or `snaptrip.toml` is committed.

**Files:**
- Create (not committed): `snaptrip.toml`, `data/home_city.json`, `data/golden/real.json`
- Create (committed): `tests/test_golden_real.py`

- [ ] **Step 1: Write the real config**

Confirm the home city with Paul before writing. The values below are London, as it appears in his export.

`snaptrip.toml`:

```toml
export_dir = "data"

[traveller]
name = "Paul Mison"
nick = "blech"

[traveller.home_city]
name = "London"
country = "United Kingdom"
country_code = "GB"
latitude = 51.5084
longitude = -0.125533
rgb = "59ead8"

[flickr]
user = "48600109393@N01"
```

`data/home_city.json`, with the same city for the golden harness:

```json
{"name": "London", "country": "United Kingdom", "country_code": "GB", "woeid": "44418", "latitude": 51.5084, "longitude": -0.125533, "rgb": "59ead8"}
```

- [ ] **Step 2: Add the optional real-export golden test**

`tests/test_golden_real.py`:

```python
"""Compare the port with the original on a real export, when one is present locally."""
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
    return trip_distances(load_trips(DATA, today=today), home_city)


def test_distances(real_trips, golden):
    expected = {t["id"]: t for t in golden["trips"]}
    for trip in real_trips:
        assert trip["distance"] == expected[trip["id"]]["distance"], trip["id"]
        assert trip["origin"]["name"] == expected[trip["id"]]["origin"], trip["id"]


@pytest.mark.parametrize("kind", ["front", "helvetica", "detail"])
def test_stats(real_trips, golden, kind):
    assert_stats_match(build_stats(real_trips, kind), golden["stats"][kind])
```

- [ ] **Step 3: Generate the real golden file (needs Docker)**

```bash
mkdir -p tests/golden/original data/golden
git archive dd630f6 main.py colors | tar -x -C tests/golden/original
docker run --rm -v "$PWD":/work -w /work python:2.7 bash -c \
  "pip install -q 'geopy<2' && python tests/golden/harness.py data data/home_city.json 2014-01-01 data/golden/real.json"
uv run pytest tests/test_golden_real.py -v
```

Expected: passes. If `test_stats[detail]` fails only on `rgb`, `rgb_start` or `rgb_scaled`, two countries tie for most days. The original picked one at random (Python 2 dict order), so report it rather than changing code.

- [ ] **Step 4: Fetch photos and build**

Paul creates a new non-commercial key at <https://www.flickr.com/services/apps/create/>, then:

```bash
export FLICKR_API_KEY=...
uv run flask --app snaptrip fetch-photos
uv run flask --app snaptrip run --debug
```

Check these by eye against the 2008 site (and the Wayback Machine's copy of `snaptrip.appspot.com`, if one exists):
- the index side panel
- the overview map and bars
- a trip with tagged photos, one with only date-matched photos, and one with none
- the Helvetica page
- a trip spanning New Year

Then build with `uv run flask --app snaptrip freeze`.

- [ ] **Step 5: Commit the optional test**

```bash
git add tests/test_golden_real.py
git commit -m "Add optional golden test against a local real export"
```
