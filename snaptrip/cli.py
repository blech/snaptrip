"""Command-line commands: fetch-photos and freeze."""
import os

import click
from flask import current_app
from flask.cli import with_appcontext
from flask_frozen import Freezer

from snaptrip import flickr, stats


def make_freezer(app):
    freezer = Freezer(app)
    trips = app.extensions["snaptrip"]["trips"]

    @freezer.register_generator
    def trip():
        for each in trips:
            yield {"trip_id": each["id"]}

    @freezer.register_generator
    def overview_year():
        for year in stats.build_stats(trips, "detail")["ordered"]["years"]:
            yield {"year": year}

    return freezer


@click.command("fetch-photos")
@click.option("--refresh", is_flag=True, help="Re-fetch trips that are already cached.")
@click.option("--trip", "trip_id", type=int, help="Fetch (or re-fetch) just this trip.")
@with_appcontext
def fetch_photos(refresh, trip_id):
    """Fetch public Flickr photos for each past trip into the cache."""
    api_key = os.environ.get("FLICKR_API_KEY")
    if not api_key:
        raise click.ClickException(
            "FLICKR_API_KEY is not set; get a key at https://www.flickr.com/services/apps/create/")
    config = current_app.config["SNAPTRIP"]
    if not config.flickr_user:
        raise click.ClickException("flickr.user is not set in snaptrip.toml")

    trips = [t for t in current_app.extensions["snaptrip"]["trips"] if t["status"] != "Future"]
    if trip_id is not None:
        trips = [t for t in trips if t["id"] == trip_id]
        if not trips:
            raise click.ClickException(f"no past trip with id {trip_id}")
        refresh = True

    try:
        nsid = flickr.resolve_nsid(config.flickr_user, api_key, config.cache_dir,
                                   http_get=flickr.requests_get)
    except (flickr.FlickrError, OSError, ValueError) as error:
        raise click.ClickException(f"could not look up Flickr user {config.flickr_user}: {error}")

    failures = flickr.fetch_all(trips, api_key, nsid, config.cache_dir,
                                http_get=flickr.requests_get, refresh=refresh, report=click.echo)
    if failures:
        click.echo(f"{len(failures)} trip(s) failed: {', '.join(str(i) for i, _ in failures)}. "
                   "Run fetch-photos again to retry them.")
        raise SystemExit(1)


@click.command("freeze")
@with_appcontext
def freeze():
    """Write the static site to the build directory."""
    make_freezer(current_app._get_current_object()).freeze()
    click.echo(f"Wrote {current_app.config['FREEZER_DESTINATION']}")


def register(app):
    app.cli.add_command(fetch_photos)
    app.cli.add_command(freeze)
