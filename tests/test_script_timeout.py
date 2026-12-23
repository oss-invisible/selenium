"""The script timeout ends a script when it says, not a second later.

`execute_async_script` with a 0.5 s timeout and a callback at 1.5 s must raise
`TimeoutException`, as under Marionette, whose timer runs for the script
timeout. The client waited `timeout + 1` for the reply, so the two ended at
the same instant and the script sometimes answered first.
"""
from __future__ import annotations

import pytest

from invisible_core.juggler.connection import EventListeners
from invisible_core.juggler.injected import CALLER_WORLD, InjectedScript
from invisible_selenium.webdriver.common.timeouts import Timeouts
from invisible_selenium.webdriver.remote.webdriver import WebDriver

pytestmark = pytest.mark.unit


class _Transport(EventListeners):
    def __init__(self):
        super().__init__()
        self.waited = []

    def send(self, method, params=None, session=None, timeout=30):
        if method == "Runtime.disposeObject":
            return {}
        assert method == "Runtime.callFunction", method
        self.waited.append(timeout)
        return {"result": {"value": None}}


class _Page:
    def __init__(self, injected):
        self.injected = injected


class _Driver(WebDriver):
    def __init__(self, page, script_timeout):
        self._page = page
        self._timeouts = Timeouts(script=script_timeout)

    def _check_alert(self):
        pass

    def _current_page(self):
        return self._page

    def _frame_id(self):
        return "F"


@pytest.mark.parametrize("name", ["execute_script", "execute_async_script"])
@pytest.mark.parametrize("seconds", [0.5, 30])
def test_the_reply_is_waited_for_the_script_timeout(name, seconds):
    transport = _Transport()
    injected = InjectedScript(transport, "S")
    transport.dispatch_event("Runtime.executionContextCreated",
                             {"executionContextId": "C",
                              "auxData": {"frameId": "F", "name": CALLER_WORLD}}, "S")

    getattr(_Driver(_Page(injected), seconds), name)("return 1")

    # A tenth of a second for the message to reach the page, no more.
    assert len(transport.waited) == 1
    assert seconds <= transport.waited[0] <= seconds + 0.1
