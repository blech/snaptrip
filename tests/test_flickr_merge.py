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
