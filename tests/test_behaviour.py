"""Calls that end on the client as they end on the stock client."""
import pytest

from invisible_selenium import _bridge
from invisible_selenium.common.exceptions import (InvalidArgumentException,
                                                  InvalidSelectorException,
                                                  WebDriverException)
from invisible_selenium.webdriver.common.keys import Keys
from invisible_selenium.webdriver.remote.webdriver import WebDriver
from invisible_selenium.webdriver.remote.webelement import _typing


def test_a_compound_class_name_is_refused():
    with pytest.raises(InvalidSelectorException, match="Compound class names"):
        _bridge.css_for("class name", "a b")
    assert _bridge.css_for("class name", "a") == ("css selector", ".a")


def test_send_keys_types_the_keys_of_a_list():
    assert _typing(([Keys.ARROW_LEFT], "a", 1)) == Keys.ARROW_LEFT + "a1"


def test_an_argument_that_cannot_be_sent_is_a_type_error():
    marshal = _bridge.Marshal.__new__(_bridge.Marshal)
    with pytest.raises(TypeError, match="not JSON serializable"):
        marshal.arguments([object()])


@pytest.mark.parametrize("rect, error", [
    ({}, InvalidArgumentException),
    ({"width": 0, "height": 0}, InvalidArgumentException),
    ({"x": 1, "y": 2}, WebDriverException),
    ({"x": 1, "y": 2, "width": 800, "height": 600}, WebDriverException),
])
def test_set_window_rect_refuses_what_it_cannot_do(rect, error):
    driver = WebDriver.__new__(WebDriver)
    driver._check_alert = lambda: None
    with pytest.raises(error):
        driver.set_window_rect(**rect)
