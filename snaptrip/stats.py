"""Trip statistics, ported from the 2008 snaptrip main.py.

The port reproduces the original's results exactly (checked against golden
output from the Python 2 code), except for the deliberate fixes noted in
links_for_trip and the division-by-zero guards in build_stats.
"""
import hashlib
from datetime import date, timedelta
from functools import cmp_to_key

from geopy.distance import geodesic

from snaptrip import colours


def _km(a, b):
    return int(geodesic((a["latitude"], a["longitude"]), (b["latitude"], b["longitude"])).km)


def home_on(homes, day):
    """The home city in effect on day; homes is [(from_date or None, city)], sorted."""
    current = homes[0][1]
    for start, city in homes:
        if start is None or start <= day:
            current = city
    return current


def trip_distances(trips, homes):
    """Work out where each trip started and ended, and how far each leg was.

    homes is [(from_date or None, city)], sorted by date. A trip leaves from
    the home of the day before it starts and returns to the home of the day
    it ends, unless it chains on from, or sits inside, the previous trip.
    Trips must be sorted by date.
    """
    previous = None
    for trip in trips:
        trip["origin"] = home_on(homes, trip["startdate"] - timedelta(days=1))
        trip["return"] = home_on(homes, trip["finishdate"])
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


# Dopplr transport types -> icon in static/images; anything else is "other".
TRANSPORT_ICONS = {"plane": "plane", "train": "train", "car": "car", "bus": "bus",
                   "ferry": "ferry", "motorcycle": "motorcycle", "cycle": "bicycle",
                   "walk": "walk", "other": "other"}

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
            if trip.get("return_transport_type") is not None:
                types = stats["types"].setdefault(
                    trip["return_transport_type"], {"trips": 0, "journeys": 0, "distance": 0})
                types["trips"] += 0.5
                types["distance"] += trip["distance"]["return"]
            if trip.get("outgoing_transport_type") is not None:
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
