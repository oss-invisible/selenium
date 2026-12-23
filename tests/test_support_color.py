"""`Color.from_string` on the forms a computed style gives."""
import pytest

from invisible_selenium.webdriver.support.color import Color, Colors


@pytest.mark.parametrize("text, rgba", [
    ("rgb(1, 2, 3)", "rgba(1, 2, 3, 1)"),
    ("rgba(1, 2, 3, 0.5)", "rgba(1, 2, 3, 0.5)"),
    ("rgba(0, 0, 0, 0)", "rgba(0, 0, 0, 0)"),
    ("rgb(10%, 20%, 30%)", "rgba(25, 51, 76, 1)"),
    ("#01ff33", "rgba(1, 255, 51, 1)"),
    ("#0f3", "rgba(0, 255, 51, 1)"),
    ("hsl(120, 100%, 25%)", "rgba(0, 128, 0, 1)"),
    ("hsla(100, 0%, 50%, 0.25)", "rgba(128, 128, 128, 0.25)"),
    ("Blue", "rgba(0, 0, 255, 1)"),
    ("transparent", "rgba(0, 0, 0, 0)"),
])
def test_a_colour_string_is_read(text, rgba):
    assert Color.from_string(text).rgba == rgba


def test_the_named_colours_and_the_other_answers():
    assert len(Colors) == 149
    colour = Color.from_string("#0f3")
    assert (colour.hex, colour.rgb, str(colour)) == ("#00ff33", "rgb(0, 255, 51)", "Color: rgba(0, 255, 51, 1)")
    assert colour == Color(0, 255, 51) and colour != Color(0, 0, 0) and hash(colour) == hash(Color(0, 255, 51))
    with pytest.raises(ValueError, match="Could not convert nothing into color"):
        Color.from_string("nothing")
