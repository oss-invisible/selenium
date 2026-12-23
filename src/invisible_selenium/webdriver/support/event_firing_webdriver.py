"""`EventFiringWebDriver`: a driver that tells a listener what it does.

It only wraps: every call goes to the driver or the element underneath, so the
page sees the same as without it.
"""
from __future__ import annotations

from ...common import exceptions as exc
from ..common.by import By
from ..remote.webdriver import WebDriver
from ..remote.webelement import WebElement
from .abstract_event_listener import AbstractEventListener


def _wrap_elements(result, ef_driver):
    if isinstance(result, EventFiringWebElement):
        return result
    if isinstance(result, WebElement):
        return EventFiringWebElement(result, ef_driver)
    if isinstance(result, list):
        return [_wrap_elements(item, ef_driver) for item in result]
    return result


def _unwrap(value):
    if isinstance(value, EventFiringWebElement):
        return value.wrapped_element
    if isinstance(value, (tuple, list)):
        return type(value)(_unwrap(item) for item in value)
    return value


class _Forwarding:
    """Shared by the two wrappers: dispatch to the listener, forward the rest.

    A subclass sets `_target` (what is wrapped), `_listener`, `_listened_driver`
    (what the listener is told) and `_wrapper` (the event firing driver)."""

    def _dispatch(self, event: str, event_args: tuple, method: str, args: tuple):
        getattr(self._listener, "before_%s" % event)(*event_args)
        try:
            result = getattr(self._target, method)(*args)
        except Exception as error:
            self._listener.on_exception(error, self._listened_driver)
            raise
        getattr(self._listener, "after_%s" % event)(*event_args)
        return _wrap_elements(result, self._wrapper)

    def __setattr__(self, name, value) -> None:
        if name.startswith("_") or not hasattr(self._target, name):
            object.__setattr__(self, name, value)
            return
        try:
            setattr(self._target, name, value)
        except Exception as error:
            self._listener.on_exception(error, self._listened_driver)
            raise

    def __getattr__(self, name):
        try:
            found = getattr(self._target, name)
        except Exception as error:
            self._listener.on_exception(error, self._listened_driver)
            raise
        if not callable(found):
            return found

        def call(*args, **kwargs):
            try:
                return _wrap_elements(found(*args, **kwargs), self._wrapper)
            except Exception as error:
                self._listener.on_exception(error, self._listened_driver)
                raise
        return call


class EventFiringWebDriver(_Forwarding):
    """A wrapper around a driver that fires events on an `AbstractEventListener`."""

    def __init__(self, driver: WebDriver, event_listener: AbstractEventListener) -> None:
        if not isinstance(driver, WebDriver):
            raise exc.WebDriverException("A WebDriver instance must be supplied")
        if not isinstance(event_listener, AbstractEventListener):
            raise exc.WebDriverException(
                "Event listener must be a subclass of AbstractEventListener")
        self._target = self._listened_driver = driver
        self._listener = event_listener
        self._wrapper = self

    @property
    def wrapped_driver(self) -> WebDriver:
        return self._target

    def get(self, url: str) -> None:
        self._dispatch("navigate_to", (url, self._target), "get", (url,))

    def back(self) -> None:
        self._dispatch("navigate_back", (self._target,), "back", ())

    def forward(self) -> None:
        self._dispatch("navigate_forward", (self._target,), "forward", ())

    def execute_script(self, script: str, *args):
        return self._dispatch("execute_script", (script, self._target),
                              "execute_script", (script,) + _unwrap(args))

    def execute_async_script(self, script: str, *args):
        return self._dispatch("execute_script", (script, self._target),
                              "execute_async_script", (script,) + _unwrap(args))

    def close(self) -> None:
        self._dispatch("close", (self._target,), "close", ())

    def quit(self) -> None:
        self._dispatch("quit", (self._target,), "quit", ())

    def find_element(self, by=By.ID, value=None):
        return self._dispatch("find", (by, value, self._target), "find_element", (by, value))

    def find_elements(self, by=By.ID, value=None):
        return self._dispatch("find", (by, value, self._target), "find_elements", (by, value))


class EventFiringWebElement(_Forwarding):
    """A wrapper around an element, firing the events of its driver."""

    def __init__(self, webelement: WebElement, ef_driver: EventFiringWebDriver) -> None:
        self._target = webelement
        self._wrapper = ef_driver
        self._listened_driver = ef_driver.wrapped_driver
        self._listener = ef_driver._listener

    @property
    def wrapped_element(self) -> WebElement:
        return self._target

    def click(self) -> None:
        self._dispatch("click", (self._target, self._listened_driver), "click", ())

    def clear(self) -> None:
        self._dispatch("change_value_of", (self._target, self._listened_driver), "clear", ())

    def send_keys(self, *value) -> None:
        self._dispatch("change_value_of", (self._target, self._listened_driver), "send_keys", value)

    def find_element(self, by=By.ID, value=None):
        return self._dispatch("find", (by, value, self._listened_driver), "find_element", (by, value))

    def find_elements(self, by=By.ID, value=None):
        return self._dispatch("find", (by, value, self._listened_driver), "find_elements", (by, value))


WebElement.register(EventFiringWebElement)

__all__ = ["EventFiringWebDriver", "EventFiringWebElement"]
