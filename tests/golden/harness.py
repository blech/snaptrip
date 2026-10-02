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
