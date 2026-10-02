"""The overview page's world map: an SVG shaded by time spent in each country."""
import json
from functools import lru_cache
from html import escape
from pathlib import Path

WIDTH, HEIGHT = 440, 190          # the size of the old Google chart
LAT_TOP, LAT_BOTTOM = 84.0, -58.0  # crop the poles, as the old chart did
DATA = Path(__file__).parent / "data" / "countries-110m.json"


@lru_cache(maxsize=1)
def _countries():
    return json.loads(DATA.read_text())


def _point(lon, lat):
    x = (lon + 180) * WIDTH / 360
    y = (LAT_TOP - lat) * HEIGHT / (LAT_TOP - LAT_BOTTOM)
    return f"{x:.1f},{y:.1f}"


def render_svg(fills):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" class="worldmap" '
             f'width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">']
    for country in _countries():
        d = " ".join("M" + " L".join(_point(lon, lat) for lon, lat in ring) + " Z"
                     for ring in country["rings"])
        fill = fills.get(country["code"], "#ffffff")
        parts.append(f'<path d="{d}" fill="{escape(fill)}" fill-rule="evenodd" '
                     f'stroke="#bbbbbb" stroke-width="0.4" data-code="{escape(country["code"])}"/>')
    parts.append("</svg>")
    return "\n".join(parts)
