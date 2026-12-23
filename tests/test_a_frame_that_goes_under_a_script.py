"""A frame that leaves between the frame check and the script is a discarded browsing context, as Marionette answers."""
import pytest

from invisible_core.juggler.injected import FrameDetached
from invisible_selenium import _bridge
from invisible_selenium.common import exceptions as exc
from invisible_selenium.webdriver.common.by import By
from invisible_selenium.webdriver.remote.webdriver import WebDriver
from invisible_selenium.webdriver.support.relative_locator import locate_with


class _Injected:
    def caller_context(self, frame_id):
        raise FrameDetached("Frame was detached: %s is not attached to the page" % frame_id)


class _Page:
    injected = _Injected()


def test_a_frame_gone_before_the_script_is_a_discarded_browsing_context():
    with pytest.raises(exc.NoSuchWindowException, match="^Message: Browsing context has been discarded"):
        _bridge.Marshal(None, _Page(), "frame-1")


def test_a_frame_gone_under_any_command_translates_the_same():
    error = _bridge.translate(FrameDetached("Frame was detached"))
    assert isinstance(error, exc.NoSuchWindowException)
    assert error.msg.startswith("Browsing context has been discarded")


class _Gone:
    """A page whose frame leaves before the utility world is asked for."""

    class injected:
        @staticmethod
        def in_current_world(call, timeout):
            return ["node-1", "node-2"]

        @staticmethod
        def context_id(frame_id):
            raise FrameDetached("Frame was detached")


def _driver_on(page):
    driver = object.__new__(WebDriver)
    driver._check_alert = lambda: None
    driver._current_page = lambda: page
    driver._frame_id = lambda: "frame-1"
    return driver


@pytest.mark.parametrize("command", [
    lambda driver: driver._active_element(),
    lambda driver: driver._find_relative(locate_with(By.TAG_NAME, "p")),
], ids=["active_element", "find_relative"])
def test_a_frame_gone_under_a_command_is_a_discarded_browsing_context(command):
    with pytest.raises(exc.NoSuchWindowException, match="^Message: Browsing context has been discarded"):
        command(_driver_on(_Gone()))
