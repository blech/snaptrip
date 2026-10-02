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
