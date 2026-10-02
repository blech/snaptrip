"""One function per page."""
from flask import abort, current_app, render_template
from markupsafe import Markup

from snaptrip import flickr, stats, worldmap


def _trips():
    return current_app.extensions["snaptrip"]["trips"]


def _template_globals():
    return {"traveller": current_app.extensions["snaptrip"]["traveller"], "numbers": stats.NUMBERS,
            "transport_icons": stats.TRANSPORT_ICONS}


def index():
    trips = _trips()
    return render_template("index.html", trips=trips, stats=stats.build_stats(trips, "front"))


def helvetica():
    trips = _trips()
    return render_template("helvetica.html", trips=trips, stats=stats.build_stats(trips, "helvetica"))


def _overview(statyear):
    trips = _trips()
    result = stats.build_stats(trips, "detail", statyear) if statyear else None
    if result is None:
        # No trips started that year (it only holds the end of a New Year
        # trip), so show every year, as the original's redirect did.
        result, statyear = stats.build_stats(trips, "detail"), None
    fills = {country["code"]: "#" + country["rgb_scaled"]
             for country in result["countries"].values() if "rgb_scaled" in country}
    return render_template("overview.html", trips=trips, stats=result, statyear=statyear,
                           worldmap=Markup(worldmap.render_svg(fills)))


def overview():
    return _overview(None)


def overview_year(year):
    return _overview(year)


def trip(trip_id):
    trips = _trips()
    found = next((t for t in trips if t["id"] == trip_id), None)
    if found is None:
        abort(404)
    config = current_app.config["SNAPTRIP"]
    photos = None
    if found["status"] != "Future":
        photos = flickr.photos_for_trip(trip_id, flickr.load_cache(config.cache_dir))
    return render_template("trip.html", trip=found, photos=photos,
                           links=stats.links_for_trip(trips, trip_id),
                           map_config={"tile_url": config.tile_url, "attribution": config.attribution})


def not_found(error):
    return render_template("error.html", error="There is no such page."), 404


def register(app):
    app.context_processor(_template_globals)
    app.add_url_rule("/", "index", index)
    app.add_url_rule("/helvetica/", "helvetica", helvetica)
    app.add_url_rule("/overview/", "overview", overview)
    app.add_url_rule("/overview/year/<int:year>/", "overview_year", overview_year)
    app.add_url_rule("/trip/<int:trip_id>/", "trip", trip)
    app.register_error_handler(404, not_found)
