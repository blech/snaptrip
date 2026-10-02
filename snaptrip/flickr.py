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
