"""The few NodeBox colour operations that build_stats uses.

Ported verbatim from the NodeBox `colors` library (vendored in the original
snaptrip), including its HSB clamping, so the generated colours match.
"""
from math import floor


def _hsb_to_rgb(h, s, v):
    if s == 0:
        return v, v, v
    h = h / (60.0 / 360)
    i = floor(h)
    f = h - i
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    if i == 0:
        return v, t, p
    if i == 1:
        return q, v, p
    if i == 2:
        return p, v, t
    if i == 3:
        return p, q, v
    if i == 4:
        return t, p, v
    return v, p, q


def _rgb_to_hsb(r, g, b):
    h = s = 0
    v = max(r, g, b)
    d = v - min(r, g, b)
    if v != 0:
        s = d / float(v)
    if s != 0:
        if r == v:
            h = 0 + (g - b) / d
        elif g == v:
            h = 2 + (b - r) / d
        else:
            h = 4 + (r - g) / d
    h = h * (60.0 / 360)
    if h < 0:
        h = h + 1.0
    return h, s, v


def _clamp(value):
    return max(0, min(value, 1))


class HSB:
    def __init__(self, h, s, brightness, clamp=True):
        if clamp:
            h, s, brightness = _clamp(min(h, 0.99999999)), _clamp(s), _clamp(brightness)
        self.h, self.s, self.brightness = h, s, brightness

    @property
    def rgb(self):
        return _hsb_to_rgb(self.h, self.s, self.brightness)

    def saturate(self, step=0.1):
        return HSB(self.h, self.s + step, self.brightness)

    def desaturate(self, step=0.1):
        return HSB(self.h, self.s - step, self.brightness)

    def lighten(self, step=0.1):
        return HSB(self.h, self.s, self.brightness + step)


def from_hex(hex6):
    hex6 = hex6.lstrip("#")
    r, g, b = (int(hex6[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    # A colour made from RGB keeps its HSB unclamped, as in NodeBox.
    return HSB(*_rgb_to_hsb(r, g, b), clamp=False)


def hex_from(colour):
    r, g, b = colour.rgb
    return "%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
