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


def test_freeze_survives_unknown_and_null_transport_types(tmp_path):
    from helpers import FIXTURE_EXPORT, TODAY, write_config
    from snaptrip import create_app

    data = json.loads((FIXTURE_EXPORT / "full_data.json").read_text())
    data["trips"][0]["outgoing_transport_type"] = "spaceship"
    data["trips"][1]["return_transport_type"] = None
    export = tmp_path / "export"
    export.mkdir()
    (export / "full_data.json").write_text(json.dumps(data))
    app = create_app(write_config(tmp_path, export_dir=export), today=TODAY)
    result = app.test_cli_runner().invoke(args=["freeze"])
    assert result.exit_code == 0, result.output
    overview = (tmp_path / "build" / "overview" / "index.html").read_text()
    assert "images/other.png" in overview
    assert "None.png" not in overview and "spaceship.png" not in overview


def test_freeze_leaves_unrelated_files_in_the_build_directory(app, runner):
    build = Path(app.config["SNAPTRIP"].build_dir)
    build.mkdir(parents=True)
    (build / "CNAME").write_text("trips.example.org\n")
    (build / "notes").mkdir()
    (build / "notes" / "keep.md").write_text("mine\n")
    assert runner.invoke(args=["freeze"]).exit_code == 0
    assert (build / "CNAME").read_text() == "trips.example.org\n"
    assert (build / "notes" / "keep.md").exists()
