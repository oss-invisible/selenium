"""A command whose own page went ends without error, whatever the engine answered; with the page there it raises.

firefox-77 answers such a command with a protocol error ("the page did not handle mouse event", "is disposed"), not
with a closed target.
"""
from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from invisible_core.juggler.connection import ProtocolError, TargetClosedError
from invisible_selenium import _bridge
from invisible_selenium.common import exceptions as exc

pytestmark = pytest.mark.unit

ERRORS = [exc.WebDriverException("Page.dispatchMouseEvent: the page did not handle mouse event 43 within 5 s"),
          exc.JavascriptException("boom"), ProtocolError("Page.dispatchKeyEvent", "Failed"),
          TargetClosedError("closed"), exc.NoSuchWindowException("gone")]


class _Conn:
    def __init__(self):
        self.listeners = []

    def add_listener(self, fn):
        self.listeners.append(fn)

    def remove_listener(self, fn):
        self.listeners.remove(fn)


def _page(listed=True):
    context = SimpleNamespace(pages=[])
    page = SimpleNamespace(context=context, conn=_Conn(), target_id="t1")
    if listed:
        context.pages.append(page)
    return page


@pytest.mark.parametrize("error", ERRORS, ids=lambda e: type(e).__name__)
def test_the_error_of_a_page_that_went_is_not_raised(error):
    with _bridge.closing_own_window(_page(listed=False), 5):
        raise error


@pytest.mark.parametrize("error", ERRORS, ids=lambda e: type(e).__name__)
def test_the_error_with_the_page_there_is_raised(error):
    with pytest.raises(type(error)):
        with _bridge.closing_own_window(_page(), 5):
            raise error


def test_a_disposed_actor_waits_for_the_tab_to_be_reported_gone():
    page = _page()

    def report():
        while not page.conn.listeners:
            threading.Event().wait(0.01)
        page.context.pages.remove(page)
        for listener in list(page.conn.listeners):
            listener("Browser.detachedFromTarget", {"targetId": "t1"}, None)

    reporter = threading.Thread(target=report, daemon=True)
    reporter.start()
    with _bridge.closing_own_window(page, 30):
        raise exc.WebDriverException('Runtime.callFunction: Failed "callFunction": browser::page is disposed.')
    reporter.join(5)
    assert page.conn.listeners == []


def test_a_disposed_actor_of_a_page_that_stays_is_raised_at_the_limit():
    page = _page()
    with pytest.raises(exc.WebDriverException):
        with _bridge.closing_own_window(page, 0.05):
            raise exc.WebDriverException("browser::page is disposed.")
    assert page.conn.listeners == []


def test_a_page_that_stays_waits_for_the_tab_report_and_not_for_the_commands_limit(monkeypatch):
    waited = []

    class Event:
        def set(self):
            pass

        def wait(self, timeout):
            waited.append(timeout)

    monkeypatch.setattr(_bridge, "threading", SimpleNamespace(Event=Event))
    with pytest.raises(exc.WebDriverException):
        with _bridge.closing_own_window(_page(), 300):
            raise exc.WebDriverException("browser::page is disposed.")
    assert waited == [5]
