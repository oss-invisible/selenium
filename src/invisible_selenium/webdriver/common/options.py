"""`ArgOptions`: what Selenium's Options of every browser have in common.

Arguments and capabilities, under Selenium's names. It only holds them: the
driver decides what reaches the browser, and refuses the rest by name.
"""
from __future__ import annotations

from typing import Any, Dict, List

from ...common.exceptions import InvalidArgumentException
from .proxy import Proxy


def _capability(name: str, default: Any = None, allowed=None, message: str = "") -> property:
    def get(self):
        return self._caps.get(name, default)

    def put(self, value):
        if allowed is not None and not allowed(value):
            raise ValueError(message)
        self._caps[name] = value

    return property(get, put)


class ArgOptions:
    browser_version = _capability("browserVersion")
    platform_name = _capability("platformName")
    accept_insecure_certs = _capability("acceptInsecureCerts", False)
    strict_file_interactability = _capability("strictFileInteractability", False)
    set_window_rect = _capability("setWindowRect", False)
    enable_downloads = _capability("se:downloadsEnabled", False)
    page_load_strategy = _capability(
        "pageLoadStrategy", "normal",
        lambda v: v in ("normal", "eager", "none"),
        "Strategy can only be one of the following: normal, eager, none")
    unhandled_prompt_behavior = _capability(
        "unhandledPromptBehavior", None,
        lambda v: v in ("dismiss", "accept", "dismiss and notify",
                        "accept and notify", "ignore"),
        "Behavior can only be one of the following: dismiss, accept, "
        "dismiss and notify, accept and notify, ignore")
    timeouts = _capability(
        "timeouts", None,
        lambda v: all(k in ("implicit", "pageLoad", "script") for k in v),
        "Timeout keys can only be one of the following: implicit, pageLoad, script")

    def __init__(self) -> None:
        self._caps: Dict[str, Any] = dict(self.default_capabilities)
        self._caps["pageLoadStrategy"] = "normal"
        self._arguments: List[str] = []
        self._proxy = None

    @property
    def default_capabilities(self) -> Dict[str, Any]:
        return {}

    @property
    def capabilities(self) -> Dict[str, Any]:
        return self._caps

    def set_capability(self, name: str, value: Any) -> None:
        self._caps[name] = value

    @property
    def proxy(self):
        return self._proxy

    @proxy.setter
    def proxy(self, value: Proxy) -> None:
        if not isinstance(value, Proxy):
            raise InvalidArgumentException("Only Proxy objects can be passed in.")
        self._proxy = value
        self._caps["proxy"] = value.to_capabilities()

    @property
    def arguments(self) -> List[str]:
        return self._arguments

    def add_argument(self, argument: str) -> None:
        if not argument:
            raise ValueError("argument can not be null")
        self._arguments.append(argument)

    def to_capabilities(self) -> Dict[str, Any]:
        return self._caps
