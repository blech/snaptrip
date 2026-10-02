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
