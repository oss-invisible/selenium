"""`set_window_size` gives the window the outer size asked, from a maximized window too, as with geckodriver.

Until now the viewport sent was reckoned with the frame of the maximized window, and the window that came out of the
resize, a restored one, has another: 696 px of height where 708 were asked.
"""
from __future__ import annotations

import pytest

from invisible_selenium import webdriver

pytestmark = pytest.mark.e2e

#: One height above and one below 720 px, where the density of the toolbar changes.
SIZES = [(1000, 900), (900, 600)]


def _asked_and_got(firefox_binary, scale, width, height):
    driver = webdriver.Firefox(seed=42, pin={"screen.width": 1920, "screen.height": 1080, "screen.dpr": scale},
                               binary_path=firefox_binary, headless=True)
    try:
        driver.set_window_size(width, height)
        return driver.get_window_size()
    finally:
        driver.quit()


@pytest.mark.parametrize("width,height", SIZES)
def test_at_scale_one_the_size_is_the_one_asked(firefox_binary, width, height):
    assert _asked_and_got(firefox_binary, 1.0, width, height) == {"width": width, "height": height}


@pytest.mark.parametrize("scale", [1.25, 1.5])
@pytest.mark.parametrize("width,height", [(1001, 701), (900, 600)])
def test_at_a_scale_that_is_not_whole_the_size_is_within_one_pixel(firefox_binary, scale, width, height):
    got = _asked_and_got(firefox_binary, scale, width, height)
    print("scale", scale, "asked", (width, height), "got", got)
    assert abs(got["width"] - width) <= 1 and abs(got["height"] - height) <= 1
