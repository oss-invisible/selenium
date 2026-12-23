"""Selenium's Options and Proxy, and what the driver refuses of them."""
import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import InvalidArgumentException, UnexpectedAlertPresentException
from invisible_selenium.webdriver.common.timeouts import Timeouts
from invisible_selenium.webdriver.common.options import ArgOptions
from invisible_selenium.webdriver.common.proxy import Proxy, ProxyType


def test_a_proxy_says_its_type_and_reaches_the_capabilities():
    proxy = Proxy()
    proxy.http_proxy = "some.url:1234"
    proxy.sslProxy = "ssl.proxy:1234"
    options = ArgOptions()
    options.proxy = proxy
    assert options.to_capabilities()["proxy"] == {
        "proxyType": "manual", "httpProxy": "some.url:1234", "sslProxy": "ssl.proxy:1234"}
    with pytest.raises(ValueError):
        proxy.proxy_type = ProxyType.SYSTEM
    with pytest.raises(InvalidArgumentException):
        options.proxy = {"proxyType": "manual"}


def test_the_firefox_capabilities():
    options = webdriver.FirefoxOptions()
    options.set_preference("a.b", 1)
    assert options.to_capabilities() == {
        "browserName": "firefox", "acceptInsecureCerts": False,
        "pageLoadStrategy": "normal", "moz:firefoxOptions": {"prefs": {"a.b": 1}}}


@pytest.mark.parametrize("set_it, name", [
    (lambda o: setattr(o, "proxy", Proxy({"proxyType": "direct"})), "Options.proxy"),
    (lambda o: setattr(o, "unhandled_prompt_behavior", "accept"), "unhandledPromptBehavior"),
    (lambda o: o.set_capability("webSocketUrl", True), "webSocketUrl"),
])
def test_what_would_not_reach_the_browser_is_refused_before_the_launch(set_it, name):
    options = webdriver.FirefoxOptions()
    set_it(options)
    with pytest.raises(InvalidArgumentException, match=name + " is not supported"):
        webdriver.Firefox(options=options)


def test_the_timeouts_of_the_options_are_the_sessions(monkeypatch):
    monkeypatch.setattr(webdriver.Firefox, "_launch",
                        lambda self: setattr(self, "_timeouts", Timeouts(0, 300, 30)))
    monkeypatch.setattr(webdriver.Firefox, "_teardown", lambda self: None)
    options = webdriver.FirefoxOptions()
    options.timeouts = {"implicit": 1500, "script": 2000}
    driver = webdriver.Firefox(options=options)
    assert driver.timeouts.implicit_wait == 1.5 and driver.timeouts.script == 2
    assert driver.timeouts.page_load == 300


@pytest.mark.parametrize("behavior, answered", [("ignore", 0), ("dismiss and notify", 1)])
def test_the_unhandled_prompt_behavior_is_carried_out(monkeypatch, behavior, answered):
    sent = []

    class Page:
        def send(self, method, params, **kwargs):
            sent.append(method)

    monkeypatch.setattr(webdriver.Firefox, "_launch",
                        lambda self: setattr(self, "_timeouts", Timeouts(0, 300, 30)))
    monkeypatch.setattr(webdriver.Firefox, "_teardown", lambda self: None)
    options = webdriver.FirefoxOptions()
    options.unhandled_prompt_behavior = behavior
    driver = webdriver.Firefox(options=options)
    driver._current_page = Page
    driver._pending_dialog = lambda page: {"dialogId": "1", "type": "alert", "message": "m"}
    driver._dialog_answered = lambda page: None
    with pytest.raises(UnexpectedAlertPresentException, match=behavior.split()[0]):
        driver._check_alert()
    assert sent.count("Page.handleDialog") == answered
