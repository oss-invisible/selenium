"""Selenium's Firefox attributes: the full page screenshot, and the ones refused by name."""
import base64

import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import UnknownMethodException


class _Page:
    main_frame_id = "main"

    def __init__(self):
        self.sent = []
        self.injected = self

    def evaluate(self, frame_id, script):
        assert frame_id == "main" and "scrollHeight" in script
        return {"x": 0, "y": 0, "width": 800, "height": 4000}

    def send(self, method, params):
        self.sent.append((method, params))
        return {"data": base64.b64encode(b"png").decode()}


class _Driver(webdriver.Firefox):
    def __init__(self):
        self.page = _Page()
        self._current_page = lambda: self.page
        self._check_alert = lambda: None


def test_a_full_page_screenshot_clips_the_whole_document(tmp_path):
    driver = _Driver()
    assert driver.get_full_page_screenshot_as_png() == b"png"
    assert driver.page.sent == [("Page.screenshot", {
        "mimeType": "image/png", "clip": {"x": 0, "y": 0, "width": 800, "height": 4000},
        "omitDeviceScaleFactor": False})]
    assert driver.save_full_page_screenshot(tmp_path / "a.png")
    assert (tmp_path / "a.png").read_bytes() == b"png"


@pytest.mark.parametrize("call, name", [
    (lambda d: d.command_executor, "command_executor"),
    (lambda d: d.execute("GET_CONTEXT"), "execute"),
    (lambda d: d.install_addon("a.xpi"), "install_addon"),
    (lambda d: d.uninstall_addon("a"), "uninstall_addon"),
    (lambda d: d.set_context("chrome"), "the chrome context"),
])
def test_what_is_not_there_is_refused_by_name(call, name):
    with pytest.raises(UnknownMethodException, match=name + " is not supported"):
        call(_Driver())


def test_the_content_context_is_where_the_driver_is():
    driver = _Driver()
    with driver.context(driver.CONTEXT_CONTENT):
        driver.set_context("content")
