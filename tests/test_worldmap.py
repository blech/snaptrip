import xml.etree.ElementTree as ET

from snaptrip.worldmap import render_svg

SVG = "{http://www.w3.org/2000/svg}"


def paths(svg):
    root = ET.fromstring(svg)
    return {path.get("data-code"): path for path in root.iter(f"{SVG}path")}


def test_is_well_formed_svg_of_the_old_map_size():
    root = ET.fromstring(render_svg({}))
    assert root.tag == f"{SVG}svg"
    assert (root.get("width"), root.get("height")) == ("440", "190")


def test_fills_visited_countries_and_leaves_others_white():
    found = paths(render_svg({"FR": "#123456", "AU": "#abcdef"}))
    assert found["FR"].get("fill") == "#123456"
    assert found["AU"].get("fill") == "#abcdef"
    assert found["GB"].get("fill") == "#ffffff"


def test_countries_missing_from_the_map_are_ignored():
    found = paths(render_svg({"HK": "#123456"}))
    assert "HK" not in found


def test_paths_stay_inside_the_frame_horizontally():
    for path in paths(render_svg({})).values():
        for token in path.get("d").replace("M", " ").replace("L", " ").replace("Z", " ").split():
            x = float(token.split(",")[0])
            assert -1 <= x <= 441
