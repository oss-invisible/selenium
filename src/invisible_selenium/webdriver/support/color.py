"""`Color`: the string a CSS colour property gave, as numbers.

    Color.from_string(element.value_of_css_property("color")).hex

Reads `rgb()`, `rgba()`, `hsl()`, `hsla()` (commas, as computed styles are
serialised), `#rgb`, `#rrggbb` and the colour keywords. The client parses the
string; nothing is asked of the page.
"""
from __future__ import annotations

import colorsys
import re

_NUMBER = r"\s*(\d{1,3}(?:\.\d+)?)"
_ALPHA = r"\s*(0|1|0\.\d+)"


def _call(name: str, *parts: str) -> re.Pattern:
    return re.compile(r"^\s*%s\(%s\s*\)\s*$" % (name, r"\s*,".join(parts)))


_RGB = _call("rgb", *[_NUMBER] * 3)
_RGB_PERCENT = _call("rgb", *[_NUMBER + "%"] * 3)
_RGBA = _call("rgba", *[_NUMBER] * 3, _ALPHA)
_RGBA_PERCENT = _call("rgba", *[_NUMBER + "%"] * 3, _ALPHA)
_HSL = _call("hsl", _NUMBER, _NUMBER + "%", _NUMBER + "%")
_HSLA = _call("hsla", _NUMBER, _NUMBER + "%", _NUMBER + "%", _ALPHA)
_HEX = re.compile(r"#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})")
_HEX_SHORT = re.compile(r"#([0-9a-fA-F])([0-9a-fA-F])([0-9a-fA-F])")


class Color:
    """A colour as red, green, blue (0-255) and alpha."""

    def __init__(self, red, green, blue, alpha=1):
        self.red = int(red)
        self.green = int(green)
        self.blue = int(blue)
        self.alpha = "1" if float(alpha) == 1 else str(float(alpha) or 0)

    @classmethod
    def from_string(cls, str_: str) -> "Color":
        for pattern in (_RGB, _RGBA):
            found = pattern.match(str_)
            if found:
                red, green, blue, *alpha = found.groups()
                return cls(float(red), float(green), float(blue), *alpha)
        for pattern in (_RGB_PERCENT, _RGBA_PERCENT):
            found = pattern.match(str_)
            if found:
                red, green, blue, *alpha = found.groups()
                return cls(*(float(each) / 100 * 255 for each in (red, green, blue)), *alpha)
        found = _HEX.match(str_) or _HEX_SHORT.match(str_)
        if found:
            return cls(*(int(each * (2 // len(each)), 16) for each in found.groups()))
        found = _HSL.match(str_) or _HSLA.match(str_)
        if found:
            hue, saturation, light, *alpha = found.groups()
            rgb = colorsys.hls_to_rgb(float(hue) / 360, float(light) / 100, float(saturation) / 100)
            return cls(*(round(each * 255) for each in rgb), *alpha)
        if str_.upper() in Colors:
            return Colors[str_.upper()]
        raise ValueError("Could not convert %s into color" % str_)

    @property
    def rgb(self) -> str:
        return "rgb(%d, %d, %d)" % (self.red, self.green, self.blue)

    @property
    def rgba(self) -> str:
        return "rgba(%d, %d, %d, %s)" % (self.red, self.green, self.blue, self.alpha)

    @property
    def hex(self) -> str:
        return "#%02x%02x%02x" % (self.red, self.green, self.blue)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Color):
            return self.rgba == other.rgba
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.red, self.green, self.blue, self.alpha))

    def __repr__(self) -> str:
        return "Color(red=%d, green=%d, blue=%d, alpha=%s)" % (self.red, self.green, self.blue, self.alpha)

    def __str__(self) -> str:
        return "Color: %s" % self.rgba


# The named colours of CSS Color Module Level 4. rebeccapurple is 804399 and not
# the specification's 663399, because that is what the stock client answers.
_NAMED = """
aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4
black 000000 blanchedalmond ffebcd blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0
chartreuse 7fff00 chocolate d2691e coral ff7f50 cornflowerblue 6495ed cornsilk fff8dc crimson dc143c cyan 00ffff
darkblue 00008b darkcyan 008b8b darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkgrey a9a9a9
darkkhaki bdb76b darkmagenta 8b008b darkolivegreen 556b2f darkorange ff8c00 darkorchid 9932cc darkred 8b0000
darksalmon e9967a darkseagreen 8fbc8f darkslateblue 483d8b darkslategray 2f4f4f darkslategrey 2f4f4f
darkturquoise 00ced1 darkviolet 9400d3 deeppink ff1493 deepskyblue 00bfff dimgray 696969 dimgrey 696969
dodgerblue 1e90ff firebrick b22222 floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff gainsboro dcdcdc
ghostwhite f8f8ff gold ffd700 goldenrod daa520 gray 808080 grey 808080 green 008000 greenyellow adff2f
honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082 ivory fffff0 khaki f0e68c lavender e6e6fa
lavenderblush fff0f5 lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6 lightcoral f08080 lightcyan e0ffff
lightgoldenrodyellow fafad2 lightgray d3d3d3 lightgreen 90ee90 lightgrey d3d3d3 lightpink ffb6c1
lightsalmon ffa07a lightseagreen 20b2aa lightskyblue 87cefa lightslategray 778899 lightslategrey 778899
lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00 limegreen 32cd32 linen faf0e6 magenta ff00ff maroon 800000
mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3 mediumpurple 9370db mediumseagreen 3cb371
mediumslateblue 7b68ee mediumspringgreen 00fa9a mediumturquoise 48d1cc mediumvioletred c71585
midnightblue 191970 mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead navy 000080
oldlace fdf5e6 olive 808000 olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa
palegreen 98fb98 paleturquoise afeeee palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f
pink ffc0cb plum dda0dd powderblue b0e0e6 purple 800080 rebeccapurple 804399 red ff0000 rosybrown bc8f8f
royalblue 4169e1 saddlebrown 8b4513 salmon fa8072 sandybrown f4a460 seagreen 2e8b57 seashell fff5ee
sienna a0522d silver c0c0c0 skyblue 87ceeb slateblue 6a5acd slategray 708090 slategrey 708090 snow fffafa
springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 thistle d8bfd8 tomato ff6347 turquoise 40e0d0
violet ee82ee wheat f5deb3 white ffffff whitesmoke f5f5f5 yellow ffff00 yellowgreen 9acd32
""".split()

Colors = {name.upper(): Color.from_string("#" + value) for name, value in zip(_NAMED[::2], _NAMED[1::2])}
Colors["TRANSPARENT"] = Color(0, 0, 0, 0)

__all__ = ["Color", "Colors"]
