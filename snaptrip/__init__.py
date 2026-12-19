"""snaptrip: a static site of Dopplr trips and the Flickr photos taken on them."""
import os
from pathlib import Path

from flask import Flask

from snaptrip.config import load_config
from snaptrip.export import load_trips
from snaptrip.stats import trip_distances


def create_app(config_path=None, today=None):
    config = load_config(Path(config_path or os.environ.get("SNAPTRIP_CONFIG", "snaptrip.toml")))
    trips = trip_distances(load_trips(config.export_dir, today=today), config.homes)
    nick = config.nick or next((trip["nick"] for trip in trips if trip["nick"]), None)

    app = Flask(__name__)
    app.config.update(
        SNAPTRIP=config,
        FREEZER_DESTINATION=str(config.build_dir),
        FREEZER_RELATIVE_URLS=config.relative_urls,
        # Never delete files freeze didn't write: build_dir may be shared (CNAME, .git, docs).
        FREEZER_REMOVE_EXTRA_FILES=False,
    )
    app.extensions["snaptrip"] = {
        "trips": trips,
        "traveller": {"name": config.traveller_name, "nick": nick, "homes": config.homes},
    }

    from snaptrip import cli, views
    views.register(app)
    cli.register(app)
    return app
