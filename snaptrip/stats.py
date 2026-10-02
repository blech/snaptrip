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
