"""`set_window_size` corrects the viewport by what the window that came out misses, on an engine whose window follows.

The window of a maximized page does not follow the viewport on firefox-77: correcting there takes the same pixels off
the viewport again at every round, down to nothing.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from invisible_selenium.webdriver.remote.webdriver import WebDriver

pytestmark = pytest.mark.unit


def _resize(window_of, width, height):
    """`window_of(viewport) -> (outer, inner)`; `None` is the window before the command."""
    sent = []

    def read(frame, script):
        (w, h), (iw, ih) = window_of(sent[-1] if sent else None)
        return {"w": w, "h": h, "iw": iw, "ih": ih}

    page = SimpleNamespace(main_frame_id="main", injected=SimpleNamespace(evaluate=read),
                           send=lambda method, params: sent.append(dict(params["viewportSize"])))
    WebDriver.set_window_size(SimpleNamespace(_check_alert=lambda: None, _current_page=lambda: page), width, height)
    return [(v["width"], v["height"]) for v in sent], window_of(sent[-1])[0]


def test_an_engine_whose_window_does_not_follow_is_sent_one_viewport():
    def window(viewport):
        return (1936, 1048), (1920, 963) if viewport is None else (viewport["width"], viewport["height"])

    sent, _ = _resize(window, 1000, 900)
    assert sent == [(984, 815)]


def test_an_engine_whose_window_follows_reaches_the_size_asked():
    def window(viewport):
        if viewport is None:
            return (1936, 1048), (1920, 963)
        # The restored window has a narrower frame than the maximized one.
        return (viewport["width"] + 12, viewport["height"] + 85), (viewport["width"], viewport["height"])

    sent, outer = _resize(window, 1000, 900)
    assert outer == (1000, 900) and len(sent) == 2


def test_a_density_that_changes_with_the_height_takes_three_viewports():
    rounds = []

    def window(viewport):
        if viewport is None:
            return (1936, 1048), (1920, 963)
        # The restored frame at once; the narrower density from the second viewport on.
        if viewport not in rounds:
            rounds.append(viewport)
        frame = 85 if len(rounds) == 1 else 73
        return (viewport["width"] + 12, viewport["height"] + frame), (viewport["width"], viewport["height"])

    sent, outer = _resize(window, 900, 600)
    assert outer == (900, 600) and len(sent) == 3
