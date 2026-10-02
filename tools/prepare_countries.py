"""Regenerate snaptrip/data/countries-110m.json from Natural Earth (public domain).

    uv run python tools/prepare_countries.py
"""
import json
import urllib.request
from pathlib import Path

SOURCE = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
          "master/geojson/ne_110m_admin_0_countries.geojson")
OUTPUT = Path(__file__).resolve().parent.parent / "snaptrip" / "data" / "countries-110m.json"


def country_code(properties):
    # Natural Earth leaves ISO_A2 as -99 for some countries (France, Norway);
    # ISO_A2_EH fills those gaps.
    for field in ("ISO_A2", "ISO_A2_EH"):
        code = properties.get(field)
        if code and code != "-99":
            return code
    return ""


def main():
    with urllib.request.urlopen(SOURCE) as response:
        features = json.load(response)["features"]
    countries = []
    for feature in features:
        code = country_code(feature["properties"])
        if code == "AQ":
            continue  # Antarctica is off the map
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        rings = [[[round(lon, 2), round(lat, 2)] for lon, lat in ring]
                 for polygon in polygons for ring in polygon]
        countries.append({"code": code, "name": feature["properties"].get("NAME", ""), "rings": rings})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(countries, separators=(",", ":")))
    print(f"wrote {len(countries)} countries to {OUTPUT}")


if __name__ == "__main__":
    main()
