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
    homes: list  # [(from_date or None, city dict)], sorted; the first applies from the start
    flickr_user: str | None
    tile_url: str
    attribution: str
    relative_urls: bool


def _city(city, label):
    missing = [field for field in HOME_CITY_FIELDS if field not in city]
    if missing:
        raise ConfigError(f"{label} is missing: {', '.join(missing)}")
    return {"rgb": "cccccc", **city}


def _homes(traveller):
    """[(from_date or None, city)] from traveller.home_city or dated traveller.homes."""
    home_city, homes = traveller.get("home_city"), traveller.get("homes")
    if home_city and homes:
        raise ConfigError("use traveller.home_city or traveller.homes, not both")
    if home_city:
        return [(None, _city(home_city, "traveller.home_city"))]
    if not homes:
        raise ConfigError(
            "traveller.home_city is required (or dated traveller.homes): the export has "
            "no home city, and trip distances depend on it")
    result = []
    for number, home in enumerate(homes, start=1):
        home = dict(home)
        start = home.pop("from", None)
        if number > 1 and start is None:
            raise ConfigError(f"traveller.homes[{number}] needs a 'from' date")
        if result and result[-1][0] is not None and start <= result[-1][0]:
            raise ConfigError("traveller.homes must be in date order")
        result.append((None if number == 1 else start, _city(home, f"traveller.homes[{number}]")))
    return result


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
    homes = _homes(traveller)

    export_dir = directory("export_dir", "data")
    cache_dir = directory("cache_dir", "cache")
    build_dir = directory("build_dir", "build")
    for label, protected in (("the config directory", base), ("export_dir", export_dir),
                            ("cache_dir", cache_dir)):
        if build_dir == protected or build_dir in protected.parents:
            raise ConfigError(f"build_dir must not be or contain {label} ({protected})")

    relative_urls = raw.get("relative_urls", True)
    if not isinstance(relative_urls, bool):
        raise ConfigError("relative_urls must be true or false")

    flickr = raw.get("flickr") or {}
    map_settings = raw.get("map") or {}
    return Config(
        export_dir=export_dir,
        cache_dir=cache_dir,
        build_dir=build_dir,
        traveller_name=name,
        nick=traveller.get("nick"),
        homes=homes,
        flickr_user=flickr.get("user"),
        tile_url=map_settings.get("tile_url", DEFAULT_TILE_URL),
        attribution=map_settings.get("attribution", DEFAULT_ATTRIBUTION),
        relative_urls=relative_urls,
    )
