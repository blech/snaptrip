"""Load and validate snaptrip.toml."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
HOME_CITY_FIELDS = ("name", "country", "country_code", "latitude", "longitude")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    export_dir: Path
    cache_dir: Path
    build_dir: Path
    traveller_name: str
    nick: str | None
    home_city: dict
    flickr_user: str | None
    tile_url: str
    attribution: str


def load_config(path):
    path = Path(path)
    if not path.exists():
        raise ConfigError(
            f"{path} not found; copy snaptrip.example.toml to snaptrip.toml and edit it")
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    base = path.resolve().parent

    def directory(key, default):
        return (base / raw.get(key, default)).resolve()

    traveller = raw.get("traveller") or {}
    name = traveller.get("name")
    if not name:
        raise ConfigError("traveller.name is required")
    home_city = traveller.get("home_city")
    if not home_city:
        raise ConfigError(
            "traveller.home_city is required: the export has no home city, "
            "and trip distances depend on it")
    missing = [field for field in HOME_CITY_FIELDS if field not in home_city]
    if missing:
        raise ConfigError(f"traveller.home_city is missing: {', '.join(missing)}")

    export_dir = directory("export_dir", "data")
    cache_dir = directory("cache_dir", "cache")
    build_dir = directory("build_dir", "build")
    for label, protected in (("the config directory", base), ("export_dir", export_dir),
                            ("cache_dir", cache_dir)):
        if build_dir == protected or build_dir in protected.parents:
            raise ConfigError(f"build_dir must not be or contain {label} ({protected})")

    flickr = raw.get("flickr") or {}
    map_settings = raw.get("map") or {}
    return Config(
        export_dir=export_dir,
        cache_dir=cache_dir,
        build_dir=build_dir,
        traveller_name=name,
        nick=traveller.get("nick"),
        home_city={"rgb": "cccccc", **home_city},
        flickr_user=flickr.get("user"),
        tile_url=map_settings.get("tile_url", DEFAULT_TILE_URL),
        attribution=map_settings.get("attribution", DEFAULT_ATTRIBUTION),
    )
