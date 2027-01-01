"""A click that navigates runs under the page load timeout, from the press.

Marionette wraps the click in the same timed promise as the load it starts
(`navigate.sys.mjs`, `waitForNavigationCompleted`), so a limit shorter than
the navigation ends the command even when the page has loaded by the time the
wait looks. Until 77.12.0 the limit ran from the moment the navigation was
seen and only bounded the wait for the state, so a page already loaded passed
under any limit. The pointer's way to the element comes before the press and
is not counted.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from invisible_core.juggler.keyboard import Hand
from invisible_selenium.common import exceptions as exc
from invisible_selenium.webdriver.remote import webelement
from invisible_selenium.webdriver.remote.webdriver import WebDriver
from invisible_selenium.webdriver.remote.webelement import WebElement

pytestmark = pytest.mark.unit


class _Clock:
    now = 100.0

    def __call__(self):
        return self.now


def _click(monkeypatch, *, limit, approach_s, load_s, navigates=True):
    clock = _Clock()
    monkeypatch.setattr(webelement.time, "monotonic", clock)

    def take(seconds):
        clock.now += seconds

    life = SimpleNamespace(
        frame=lambda fid: SimpleNamespace(navigation="nav-0"),
        wait_for_navigation_start=lambda *a, **k: "nav-1" if navigates else None,
        # The page is there when the wait looks, however long it took.
        wait_for_state=lambda *a, **k: None)
    page = SimpleNamespace(
        main_frame_id="main", lifecycle=life,
        actions=SimpleNamespace(
            hand=Hand(),
            click_at=lambda x, y: (take(approach_s), take(load_s)),
            pointer_rest_ms=lambda: load_s * 1000.0))
    page.context = SimpleNamespace(pages=[page])  # the tab is open
    driver = object.__new__(WebDriver)
    driver._page_load_strategy = "normal"
    driver._timeouts = SimpleNamespace(page_load=limit, _page_load=int(limit * 1000))
    element = object.__new__(WebElement)
    element._parent, element._page, element._frame_id = driver, page, "main"
    element._call = lambda script: {"x": 1, "y": 1, "option": False, "disabled": False}
    element.click()


def test_a_page_that_took_longer_than_the_limit_times_out(monkeypatch):
    with pytest.raises(exc.TimeoutException) as said:
        _click(monkeypatch, limit=0.01, approach_s=0.0, load_s=0.2)
    assert said.value.msg == "Navigation timed out after 10 ms"


def test_the_pointer_s_way_to_the_element_is_not_the_page_s_time(monkeypatch):
    _click(monkeypatch, limit=0.5, approach_s=10.0, load_s=0.2)


def test_a_click_that_navigates_nowhere_has_no_limit(monkeypatch):
    _click(monkeypatch, limit=0.01, approach_s=0.0, load_s=0.2, navigates=False)
