"""`get` waits through an interruption as geckodriver does, and names an error
page as an error page.

A navigation that another document replaces before it commits - the previous
page's own `location.replace`, a form submit, going back - or that the page
stops (`document.open()`, `window.stop()`) is waited through by Marionette's
classic `get`: its listener ends on the next document that loads after the page
unloaded, or at the page load timeout. Measured on Selenium 4.51, geckodriver
0.37.1 and retail Firefox 151 (`C:/tmp/b230/oracle_selenium_class.py`,
2026-10-14): returned in 0.3 s on the page the page sent itself to. Until 0.5.2
this raised WebDriverException in the words of WebDriver BiDi's
NavigationManager, "A new navigation interrupted an unfinished navigation",
which the classic `get` never says ([B302]). A load that failed is still
geckodriver's "Reached error page".
"""
from __future__ import annotations

import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from invisible_core.juggler.injected import ContextDestroyed
from invisible_core.juggler.lifecycle import (NavigationError, NavigationInterrupted,
                                              Lifecycle, NavigationMark)
from invisible_selenium.common import exceptions as exc
from invisible_selenium.webdriver.remote.webdriver import WebDriver

pytestmark = pytest.mark.unit


def _driver(raised, waited):
    def goto(url, **kwargs):
        raise raised

    def wait_for_new_navigation(frame_id, since, state, timeout=None, **kwargs):
        waited.append((since.navigation, state, kwargs.get("replaced")))
        return "nav-2"

    page = SimpleNamespace(
        main_frame_id="main",
        injected=SimpleNamespace(evaluate=lambda *a, **k: 0),
        lifecycle=SimpleNamespace(
            goto=goto, wait_for_new_navigation=wait_for_new_navigation,
            frame=lambda fid: None,
            mark=lambda fid: NavigationMark("nav-2", 0, 0)))
    driver = object.__new__(WebDriver)
    driver._check_alert = lambda: None
    driver._current_page = lambda: page
    driver._timeouts = SimpleNamespace(page_load=5)
    return driver


def test_an_interruption_is_waited_through_to_the_document_after_ours():
    said = ('Navigation to "http://a/next" is interrupted by another '
            'navigation to "http://a/landed"')
    waited = []
    assert _driver(NavigationInterrupted(said, "nav-1"), waited).get("http://a/next") is None
    # The first navigation after OURS, which may have started already, and
    # any document that replaces it, as Marionette's listener follows one.
    assert waited == [("nav-1", "load", "follow")]


def test_a_stop_by_the_page_is_waited_through_the_same_way():
    waited = []
    assert _driver(NavigationError("NS_BINDING_ABORTED", "nav-1"), waited).get("http://a/next") is None
    assert waited == [("nav-1", "load", "follow")]


def test_an_aborted_load_is_still_an_error_page():
    with pytest.raises(exc.WebDriverException) as e:
        _driver(NavigationError("NS_ERROR_UNKNOWN_HOST", "nav-1"), []).get("http://nowhere/")
    assert e.value.msg == "Reached error page: NS_ERROR_UNKNOWN_HOST"


class _LateLifecycle:
    """The engine's order: the stop is said first, and what the page did to
    make it (`late`) only reaches the client at the next round trip to the
    page, or while the client is already waiting."""

    def __init__(self, raised, late):
        self.raised, self.late = raised, late
        self.navigation, self.same_document = "nav-1", 0
        self.states_waited = []

    def deliver(self):
        if self.late == "document.open":
            self.same_document += 1
        elif self.late == "location.replace":
            self.navigation = "nav-2"
        self.late = None

    def frame(self, frame_id):
        return None

    def mark(self, frame_id):
        return NavigationMark(self.navigation, self.same_document, 0)

    def goto(self, url, **kwargs):
        raise self.raised

    def wait_for_new_navigation(self, frame_id, since, state, timeout=None,
                                **kwargs):
        self.deliver()
        if (self.same_document != since.same_document
                or self.navigation != since.navigation):
            return self.navigation
        raise TimeoutError("no new navigation")

    def wait_for_navigation_start(self, frame_id, previous, timeout=None):
        return "nav-1"

    def wait_for_state(self, frame_id, state, navigation=None, timeout=None):
        if navigation is not None:
            raise self.raised
        self.states_waited.append(state)


def _late_driver(late):
    life = _LateLifecycle(NavigationError("NS_BINDING_ABORTED", "nav-1"), late)
    page = SimpleNamespace(
        main_frame_id="main", lifecycle=life,
        injected=SimpleNamespace(evaluate=lambda *a, **k: life.deliver()))
    driver = object.__new__(WebDriver)
    driver._check_alert = lambda: None
    driver._current_page = lambda: page
    driver._timeouts = SimpleNamespace(page_load=5, _page_load=5000)
    driver._page_load_strategy = "normal"
    return driver, page, life


@pytest.mark.parametrize("late", ["document.open", None])
def test_a_get_the_page_stopped_times_out_whenever_its_cause_is_told(late):
    driver, _, _ = _late_driver(late)
    with pytest.raises(exc.TimeoutException) as e:
        driver.get("http://a/next")
    assert e.value.msg == "Navigation timed out after 5000 ms"


def test_a_click_waits_for_the_document_told_after_the_stop():
    driver, page, life = _late_driver("location.replace")
    driver._await_click_navigation(page, "main", None, time.monotonic())
    assert life.states_waited == ["load"]


def test_a_click_the_page_stopped_waits_for_nothing():
    driver, page, life = _late_driver(None)
    driver._await_click_navigation(page, "main", None, time.monotonic())
    assert life.states_waited == []


@pytest.mark.parametrize("road", ["get", "click"])
def test_time_running_out_while_the_pages_world_changes_is_the_timeout(road):
    driver, page, _ = _late_driver(None)

    def destroyed(*a, **k):
        raise ContextDestroyed("Execution context was destroyed")

    page.injected.evaluate = destroyed
    with pytest.raises(exc.TimeoutException) as e:
        if road == "get":
            driver.get("http://a/next")
        else:
            driver._await_click_navigation(page, "main", None, time.monotonic())
    assert e.value.msg == "Navigation timed out after 5000 ms"


def test_ours_that_starts_after_the_old_pages_navigation_committed_is_waited():
    """The old page's `window.location` commits after our command and before
    ours starts, then ours loads: `get` returns on it. The real Lifecycle of
    the core, fed the engine's events."""
    connection = MagicMock()
    connection.delivered = 1
    connection.ends_waits.return_value = False
    life = Lifecycle(connection, "session")

    def say(method, **params):
        connection.delivered += 1
        life._on_event(method, dict(params, frameId="main"))

    say("Page.navigationStarted", navigationId="theirs")

    def send_placed(*a, **k):
        after = connection.delivered
        say("Page.navigationCommitted", navigationId="theirs",
            url="http://a/theirs")
        return {"navigationId": "ours"}, after

    connection.send_placed.side_effect = send_placed
    told = []

    def round_trip(*a, **k):
        if not told:
            told.append(True)
            say("Page.navigationStarted", navigationId="ours")
            say("Page.navigationCommitted", navigationId="ours",
                url="http://a/ours")
            say("Page.eventFired", name="load")

    page = SimpleNamespace(main_frame_id="main", lifecycle=life,
                           injected=SimpleNamespace(evaluate=round_trip))
    driver = object.__new__(WebDriver)
    driver._check_alert = lambda: None
    driver._current_page = lambda: page
    driver._timeouts = SimpleNamespace(page_load=1, _page_load=1000)
    driver._page_load_strategy = "normal"
    assert driver.get("http://a/ours") is None
    assert told and life.frame("main").url == "http://a/ours"


class _Loaded:
    """The real Lifecycle of the core on a frame that has already committed
    and loaded the page being left, as every browser in use has."""

    def __init__(self):
        connection = MagicMock()
        connection.delivered = 1
        connection.ends_waits.return_value = False
        self.connection = connection
        self.life = Lifecycle(connection, "session")
        self.document("left", "http://a/old")

    def say(self, method, **params):
        self.connection.delivered += 1
        self.life._on_event(method, dict(params, frameId="main"))

    def document(self, navigation, url):
        self.say("Page.navigationStarted", navigationId=navigation)
        self.say("Page.navigationCommitted", navigationId=navigation, url=url)
        self.say("Page.eventFired", name="load")

    def stops_ours(self, then):
        """`get` is answered, the engine says ours is stopped, and `then` is
        told at the client's first round trip to the page."""
        def send_placed(*a, **k):
            after = self.connection.delivered
            self.say("Page.navigationStarted", navigationId="ours")
            self.say("Page.navigationAborted", navigationId="ours",
                     errorText="NS_BINDING_ABORTED")
            return {"navigationId": "ours"}, after

        self.connection.send_placed.side_effect = send_placed
        self.round_trips = 0

        def round_trip(*a, **k):
            self.round_trips += 1
            if self.round_trips == 1:
                then()

        page = SimpleNamespace(main_frame_id="main", lifecycle=self.life,
                               injected=SimpleNamespace(evaluate=round_trip))
        driver = object.__new__(WebDriver)
        driver._check_alert = lambda: None
        driver._current_page = lambda: page
        driver._timeouts = SimpleNamespace(page_load=0.3, _page_load=300)
        driver._page_load_strategy = "normal"
        return driver


def test_the_page_left_is_not_taken_for_the_document_after_ours():
    loaded = _Loaded()
    driver = loaded.stops_ours(then=lambda: None)
    with pytest.raises(exc.TimeoutException):
        driver.get("http://a/ours")


def test_a_replacement_committed_before_the_round_trip_ends_the_wait():
    loaded = _Loaded()
    driver = loaded.stops_ours(
        then=lambda: loaded.document("theirs", "http://a/theirs"))
    assert driver.get("http://a/ours") is None
    assert loaded.life.frame("main").url == "http://a/theirs"


def test_a_replacement_stopped_after_its_commit_is_judged_once():
    loaded = _Loaded()

    def replaced_and_stopped():
        loaded.say("Page.navigationStarted", navigationId="theirs")
        loaded.say("Page.navigationCommitted", navigationId="theirs",
                   url="http://a/theirs")
        loaded.say("Page.navigationAborted", navigationId="theirs",
                   errorText="NS_BINDING_ABORTED")

    driver = loaded.stops_ours(then=replaced_and_stopped)
    with pytest.raises(exc.TimeoutException):
        driver.get("http://a/ours")
    assert loaded.round_trips == 2
