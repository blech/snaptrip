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


def test_html_in_notes_is_rendered(tmp_path):
    import shutil

    from helpers import FIXTURE_EXPORT, TODAY, write_config
    from snaptrip import create_app

    export = tmp_path / "export"
    export.mkdir()
    shutil.copy(FIXTURE_EXPORT / "full_data.json", export / "full_data.json")
    ics = (FIXTURE_EXPORT / "trips.ics").read_text().replace(
        "DESCRIPTION:Conference week.\\n\\nDim sum every day.",
        'DESCRIPTION:Staying in <a href="http://example.org/hotel">the hotel</a>.'
        "\\n\\n<strike>Dim sum</strike> every day.")
    (export / "trips.ics").write_text(ics)
    client = create_app(write_config(tmp_path, export_dir=export), today=TODAY).test_client()
    page = text(client.get("/trip/104/"))
    assert 'Staying in <a href="http://example.org/hotel">the hotel</a>.' in page
    assert "<strike>Dim sum</strike> every day." in page


def test_pin_passes_accuracy_so_the_map_can_zoom(app, client):
    write_cache(app, 101, dated=[photo("1", lat=42.36, lon=-71.06, accuracy=16),
                                 photo("2", lat=42.3, lon=-71.1, accuracy="6")])
    page = text(client.get("/trip/101/"))
    assert "return centermap(42.36, -71.06, 16)" in page
    assert "return centermap(42.3, -71.1, 6)" in page
    assert "map.setView([latitude, longitude], zoom_for(accuracy))" in page


def test_map_starts_from_the_home_of_the_time(tmp_path):
    from datetime import date

    from helpers import HOME_CITY, SAN_FRANCISCO, TODAY, write_config
    from snaptrip import create_app

    config = write_config(tmp_path, home_city=None, homes=[
        HOME_CITY, {"from": date(2008, 3, 1), **SAN_FRANCISCO}])
    client = create_app(config, today=TODAY).test_client()
    assert "var origin = [51.5084, -0.125533];" in text(client.get("/trip/101/"))
    assert "var origin = [37.7749, -122.419];" in text(client.get("/trip/107/"))
