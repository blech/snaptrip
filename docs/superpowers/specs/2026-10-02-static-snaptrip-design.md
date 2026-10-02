# Static snaptrip — design

Date: 2026-10-02
Branch: `py3`

## Goal

Revive snaptrip as a static site generated from a Dopplr data export plus the
owner's public Flickr photos. The primary user is the original author with
their own export; a secondary goal is that anyone with a Dopplr export can
clone the repo, configure it, and build their own site.

The revival is faithful: same pages, same look (`core.css`, existing images),
same stats logic. Only things that no longer work are replaced.

## Non-goals

- No runtime server in production; output is plain files.
- No Dopplr API, no login, no sessions, no multi-user views (`/where/<who>`,
  `/overview/<who>`).
- No writes to Flickr (machine-tagging and geotagging endpoints are dropped).
- No private Flickr photos, no OAuth.
- Dropped pages and features: Flickr sets pages (`/sets/…`), CSV export,
  feedback form, Blogspot news feed, Google Analytics.
- No client-side photo paging in this version (possible later addition).
- No redesign; responsive restyling is a possible later step.

## Inputs

- **Dopplr export** directory (default `data/`, never committed):
  - `full_data.json` — `trips[]` is the primary source. Each trip has `id`,
    `url` (`http://www.dopplr.com/trip/<nick>/<id>`), `start`, `finish`
    (`YYYY-MM-DD`), `city` (`name`, `country`, `country_code`, `region`,
    `woeid`, `rgb`, `latitude`, `longitude`, …), `outgoing_transport_type`,
    `return_transport_type`, `tag`.
  - `trips.ics` — supplies trip notes (`DESCRIPTION`). The ICS `UID` does not
    contain the trip ID, so a VEVENT matches a trip when `DTSTART` equals
    `start`, `DTEND` equals `finish` + 1 day (ICS end dates are exclusive),
    and `LOCATION` begins with the trip's city name. The trailing
    "\n\nNo notes so far." boilerplate is stripped; an empty result means no
    notes. Unmatched trips have no notes.
  - Other files (`beentheres.tsv`, `created_places.kml`, `answers.txt`) are
    ignored.
- **`snaptrip.toml`** (committed example `snaptrip.example.toml`; the real
  one may be committed or not at the owner's choice — it holds no secrets):

  ```toml
  export_dir = "data"

  [traveller]
  name = "Paul Mison"
  nick = "blech"            # optional; derived from trip URLs if absent
  [traveller.home_city]
  name = "London"
  country = "United Kingdom"
  country_code = "GB"
  latitude = 51.5084
  longitude = -0.125533
  rgb = "59ead8"

  [flickr]
  user = "blech"            # username or NSID (contains "@N")

  [map]
  tile_url = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
  attribution = "&copy; OpenStreetMap contributors"
  ```

  `home_city` is required because the export has no traveller record and the
  distance logic depends on it.
- **`FLICKR_API_KEY`** environment variable. Never stored in config or code.

## Architecture

Flask application with Frozen-Flask for static output.

### Commands

- `flask --app snaptrip run --debug` — dev server with reload.
- `flask --app snaptrip fetch-photos [--refresh] [--trip ID]` — populate the
  Flickr cache. Skips cached trips unless `--refresh`; `--trip` limits to one
  trip.
- `flask --app snaptrip freeze` — write the static site to `build/`.

`run` and `freeze` never call Flickr.

### Routes

URLs keep the original scheme, with trailing slashes so that Frozen-Flask
writes `…/index.html`.

| Route | Page | Template | Original |
|---|---|---|---|
| `/` | trip list + front-page stats | `index.html` | `/` |
| `/helvetica/` | Helvetica variant | `helvetica.html` | `/?hel=1` |
| `/overview/` | detail stats + world map | `overview.html` | `/overview/` |
| `/overview/year/<int:year>/` | per-year stats | `overview.html` | `/overview/year/<y>` |
| `/trip/<int:trip_id>/` | trip page + photos + map | `trip.html` | `/trip/<id>` |

Freezing enumerates every trip ID and every year that has past trips. An
`/overview/year/<y>/` page for a year with no trips does not exist (the
original redirected; here the URL is simply never generated).

The `compact` variant of the Helvetica page (`?compact=1`) is dropped.

### Layout

```
snaptrip/
  __init__.py     create_app(config_path=None): load config + export, register
                  views and CLI commands
  config.py       load and validate snaptrip.toml
  export.py       load trips from an export directory
  stats.py        ported trip/stat logic (pure functions)
  flickr.py       Flickr search, cache read/write, merge (no Flask)
  worldmap.py     SVG choropleth (no Flask)
  views.py        one function per route
  cli.py          fetch-photos, freeze
  templates/      existing templates, converted to Jinja2 throughout
  static/         existing style/ and images/; vendored Leaflet;
                  Natural Earth country data
tests/
  fixtures/export/        synthetic full_data.json + trips.ics
  fixtures/flickr/        recorded synthetic API responses
  golden/                 Python 2 harness + README; fixture golden JSON
  test_*.py
pyproject.toml            managed with uv; pytest
snaptrip.example.toml
```

Removed from the branch: `main.py`, `app.yaml`, `index.yaml`, `feedparser.py`,
and the vendored `appengine_utilities/`, `colors/`, `flickrapi/`, `icalendar/`,
`jinja2/`, `pytz/`, plus the `geopy` submodule. History retains them.
`static/js/show-dopplr-link.user.js` is also removed (it targets dopplr.com).

`.gitignore` gains `cache/` and `build/` (alongside the existing `data/`).

### Data flow

1. `create_app` loads config, then `export.load(export_dir, home_city)`:
   - parse `start`/`finish` to dates; derive `nick` from `url`;
   - sort trips by `(start, finish, id)`;
   - attach notes from `trips.ics`;
   - compute `status` (`Past`/`Ongoing`/`Future`) against a `today` that
     defaults to the current date and is injectable for tests;
   - run `stats.trip_distances(trips, home_city)` to add `origin`, `return`,
     `distance`.
   The result is held on the app object for the process lifetime.
2. A view reads the loaded trips, calls the relevant `stats` function, and
   renders its template.
3. The trip view additionally calls `flickr.photos_for_trip(trip_id, cache)`,
   which reads cached responses and merges them (see below). If the trip's
   cache file is absent, the template shows "No photos fetched yet — run
   `flask fetch-photos`."

## Ported logic (`stats.py`)

Port from `main.py`: `prettify_trips` (folded into `export.load`),
`get_trip_distances`, `build_stats`, `links_for_trip`, `hex_from`,
`get_numbers`.

Port rules:

- Reproduce Python 2 behaviour exactly, including integer division (use `//`
  wherever both operands were ints in Python 2) and the order produced by the
  `sorted(cmp=…)` calls (convert with `functools.cmp_to_key`).
- `md5.new(country).hexdigest()` → `hashlib.md5(country.encode()).hexdigest()`.
- Replace the NodeBox `colors` library with `colorsys`-based helpers
  implementing exactly the operations used: parse hex, `saturate`,
  `lighten`, `desaturate`. Their semantics are taken from
  `colors/__init__.py` and verified against the golden output.
- Distances use `geopy.distance.geodesic` (the original used Vincenty);
  tolerated difference is ±1 km per leg.
- Deliberate bug fixes (recorded as known deviations in the golden tests):
  - `links_for_trip` returned `{}` for the first trip because
    `if not trip_index` treats index 0 as not found. Fix: track "found"
    separately.
  - `city_next` used `status[city_index-1]`; fix to the status of the next
    same-city trip. (`city_prev`/`city_next` statuses also indexed the global
    status list with a city-local index; fix both to look up by trip ID.)
- Dead parameters go: no `who`, no session, no memcache.

## Flickr (`flickr.py`)

### Fetching (only from `fetch-photos`)

- REST endpoint `https://www.flickr.com/services/rest/` with `format=json`,
  `nojsoncallback=1`, `api_key=$FLICKR_API_KEY`. HTTP via `requests`; the
  HTTP call is a parameter so tests can substitute recorded responses.
- User: if `flickr.user` contains `@N` it is the NSID; otherwise resolve with
  `flickr.people.findByUsername`. Cache in `cache/flickr/user.json`.
- Per trip, two `flickr.photos.search` queries, both with `user_id=<nsid>`,
  `per_page=500`, `extras=date_taken,geo,tags,url_q,url_m`, all pages:
  1. tagged: `machine_tags=dopplr:trip=<id>`
  2. dated: `min_taken_date=<start> 00:00:00`,
     `max_taken_date=<finish> 23:59:59`
- Unauthenticated calls return public photos only; that is the privacy rule.
- Write `cache/flickr/trip-<id>.json`:
  `{"fetched_at": ISO8601, "tagged": [photo…], "dated": [photo…]}` — raw
  photo dicts as returned.

### Merging (render time, pure)

`photos_for_trip(trip_id, cache)`:

1. Union `tagged` and `dated` by photo ID; mark each photo `tagged` and/or
   `dated`.
2. Cross-trip dedupe: drop a photo that is only `dated` for this trip if it
   is `tagged` for a different trip (using an index built from all cached
   trips' `tagged` lists).
3. Sort by `datetaken`.
4. Compute the totals the template expects: `subtotal`, `geototal`,
   `tagtotal`, `totag`; set per-photo `accurate` (accuracy > 9) and
   `dopplr` (= tagged), as the original did.
5. Each photo carries `page_url = https://www.flickr.com/photos/<nsid>/<id>/`;
   images are hotlinked via `url_q`/`url_m`.

### Errors

- No `FLICKR_API_KEY`: `fetch-photos` exits 1 with a one-line explanation.
  `run` and `freeze` work and render without photos.
- `stat: fail` or network error for a trip: report it, write nothing for that
  trip, continue. Exit non-zero at the end, listing failed trip IDs. Re-running
  fetches only missing trips; no retry logic.
- User lookup failure: exit 1 before any trip is fetched.
- Photos later made private or deleted: hotlinks break until `--refresh`.
  Accepted.

## Maps

- **Trip page:** Leaflet (vendored into `static/`) replaces Google Maps v2.
  Behaviour kept: home/origin marker, destination marker, polyline between
  them, markers for geotagged photos, clicking a photo's pin pans the map.
  Tile URL and attribution come from `[map]` config, defaulting to OSM.
- **Overview world map:** `worldmap.py` generates an inline SVG from Natural
  Earth 1:110m country outlines (public domain; GeoJSON vendored into
  `static/`, simplified, projected at build time with a plain
  equirectangular projection). Each country's fill is `rgb_scaled` from
  `build_stats`, keyed by ISO alpha-2 code (`country_code`); unvisited
  countries are white, matching the old chart's `chco=ffffff,…`. This
  replaces the Google Image Charts `<img>` and the overlay PNG; the unused
  Google `intensitymap` script block is removed.

Natural Earth uses ISO alpha-2 codes with a few `-99` gaps (e.g. France,
Norway in some versions); `worldmap.py` falls back to the `ISO_A2_EH` field.

## Templates

- Move to `snaptrip/templates/`. Of the four templates rendered by webapp's
  Django-0.96 engine, `trip.html` and `error.html` are kept and converted to
  Jinja2 (`ifequal` → `if ==`); `error.html` serves Flask's 404 handler in
  the dev server. `login.html` and `form.html` are deleted (no login, no
  form).
- `sets.html`, `set.html`, `overview.csv`, `includes/header-beta.html` are
  deleted.
- Replace `http://ajax.googleapis.com/ajax/libs/jquery/1.2.6/` with a
  vendored jQuery (current 3.x) only where pages still use it; drop it where
  the only use was AJAX to removed endpoints.
- Remove the Google Analytics snippet from `footer.html`.
- Links to Dopplr (dopplr.com URLs, logo) are kept as historical references,
  but trip/place links that pointed to live Dopplr pages are not required to
  work.
- Header navigation drops links to removed pages (sets, login/logout,
  feedback).
- `static/images/google_map_overlay.png` is deleted; transport icons, pushpins
  and logos stay.

## Testing

pytest, no network.

1. **Synthetic fixture export** (`tests/fixtures/export/`, committed): about
   10 trips covering an overlapping trip, a same-day chain, a next-day chain,
   a trip spanning New Year, a "United …" country, Hong Kong, a missing
   transport type, a future trip (relative to the injected `today`). Also
   serves as a demo export (`snaptrip.example.toml` can point at it).
2. **Golden output from the Python 2 original** (`tests/golden/`): a one-off
   harness run in Docker (`python:2.7`) that stubs `google.appengine.*`,
   pins "now", imports the original `main.py` (from git history), and dumps
   `prettify_trips` → `get_trip_distances` → `build_stats` (front, detail,
   each year) and `links_for_trip` (every trip) as JSON.
   - Fixture golden files are committed.
   - Real-export golden files go under `data/golden/` (ignored); the
     corresponding test skips when absent.
   - Comparisons allow ±1 km on distances (and values derived from them) and
     encode the deliberate bug fixes as expected differences.
3. **Unit tests:** `export` (parsing, nick, sort, ICS notes), `stats` (beyond
   golden: the bug fixes), `flickr` (paging, merge, cross-trip dedupe, failed
   trip writes no cache, NSID vs username), `worldmap` (expected fills on
   expected country codes), `config` (missing `home_city` is an error).
4. **Site tests:** Flask test client renders every route against the fixture
   (200, key content present; trip page with and without a cache file).
   A freeze test builds the fixture site into a temp dir, checks expected
   `index.html` files exist, and checks every internal `href`/`src` resolves.

Visual fidelity is checked manually, against the Wayback Machine copy of
snaptrip.appspot.com if one exists.

## Open items deferred to later work

- Client-side photo paging on trip pages.
- Responsive restyle.
- Deployment target (any static host works; not chosen here).
