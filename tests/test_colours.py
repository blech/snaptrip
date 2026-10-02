from snaptrip.colours import from_hex, hex_from


def test_round_trip():
    assert hex_from(from_hex("59ead8")) == "59ead8"


def test_lighten_clamps_brightness():
    assert hex_from(from_hex("ff0000").lighten(0.5)) == "ff0000"


def test_desaturate_fully_gives_grey_at_same_brightness():
    assert hex_from(from_hex("ff0000").desaturate(1)) == "ffffff"


def test_saturating_grey_turns_it_red():
    # Grey has no hue; saturating it keeps hue 0, so it turns red.
    assert hex_from(from_hex("808080").saturate(1).lighten(0.5)) == "ff0000"


def test_operations_return_new_colours():
    colour = from_hex("336699")
    colour.lighten(0.5)
    assert hex_from(colour) == "336699"
