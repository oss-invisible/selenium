"""`Proxy` and `ProxyType`, with Selenium's names and its capability dict.

This is the object `Options.proxy` takes. The browser's own proxy is the
`proxy=` argument of `webdriver.Firefox`, and the driver refuses to start with
one of these set on its options.
"""
from __future__ import annotations

from typing import List, Optional, Union


def _kind(number: int, name: str) -> dict:
    return {"ff_value": number, "string": name}


class ProxyType:
    DIRECT = _kind(0, "DIRECT")
    MANUAL = _kind(1, "MANUAL")
    PAC = _kind(2, "PAC")
    RESERVED_1 = _kind(3, "RESERVED1")
    AUTODETECT = _kind(4, "AUTODETECT")
    SYSTEM = _kind(5, "SYSTEM")
    UNSPECIFIED = _kind(6, "UNSPECIFIED")

    @classmethod
    def load(cls, value) -> dict:
        if isinstance(value, dict):
            value = value.get("string")
        name = str(value).upper()
        for kind in vars(cls).values():
            if isinstance(kind, dict) and kind["string"] == name:
                return kind
        raise Exception("No proxy type is found for %s" % name)


#: The fields of the capability, in the order Selenium writes them.
_FIELDS = ("autodetect", "httpProxy", "proxyAutoconfigUrl", "sslProxy", "noProxy",
           "socksProxy", "socksUsername", "socksPassword", "socksVersion")


def _field(name: str, kind: dict) -> property:
    """A field whose assignment decides the proxy type."""
    def get(self):
        return getattr(self, name)

    def put(self, value):
        if name == "autodetect" and not isinstance(value, bool):
            raise ValueError("Autodetect proxy value needs to be a boolean")
        self.proxy_type = kind
        setattr(self, name, value)

    return property(get, put)


class Proxy:
    proxyType: dict = ProxyType.UNSPECIFIED
    autodetect: bool = False
    httpProxy: str = ""
    noProxy: Union[str, List[str]] = ""
    proxyAutoconfigUrl: str = ""
    sslProxy: str = ""
    socksProxy: str = ""
    socksUsername: str = ""
    socksPassword: str = ""
    socksVersion: Optional[int] = None

    auto_detect = _field("autodetect", ProxyType.AUTODETECT)
    http_proxy = _field("httpProxy", ProxyType.MANUAL)
    no_proxy = _field("noProxy", ProxyType.MANUAL)
    proxy_autoconfig_url = _field("proxyAutoconfigUrl", ProxyType.PAC)
    ssl_proxy = _field("sslProxy", ProxyType.MANUAL)
    socks_proxy = _field("socksProxy", ProxyType.MANUAL)
    socks_username = _field("socksUsername", ProxyType.MANUAL)
    socks_password = _field("socksPassword", ProxyType.MANUAL)
    socks_version = _field("socksVersion", ProxyType.MANUAL)

    def __init__(self, raw: Optional[dict] = None) -> None:
        if raw is None:
            return
        if not isinstance(raw, dict):
            raise TypeError("`raw` must be a dict, got %s" % type(raw))
        if raw.get("proxyType"):
            self.proxy_type = ProxyType.load(raw["proxyType"])
        for name, attribute in (
                ("httpProxy", "http_proxy"), ("noProxy", "no_proxy"),
                ("proxyAutoconfigUrl", "proxy_autoconfig_url"),
                ("sslProxy", "ssl_proxy"), ("autodetect", "auto_detect"),
                ("socksProxy", "socks_proxy"), ("socksUsername", "socks_username"),
                ("socksPassword", "socks_password"), ("socksVersion", "socks_version")):
            if raw.get(name):
                setattr(self, attribute, raw[name])

    @property
    def proxy_type(self) -> dict:
        return self.proxyType

    @proxy_type.setter
    def proxy_type(self, value: dict) -> None:
        if self.proxyType not in (ProxyType.UNSPECIFIED, value):
            raise ValueError(
                "Specified proxy type (%s) not compatible with current setting (%s)"
                % (value, self.proxyType))
        self.proxyType = value

    def to_capabilities(self) -> dict:
        caps = {"proxyType": self.proxyType["string"].lower()}
        for name in _FIELDS:
            if getattr(self, name):
                caps[name] = getattr(self, name)
        return caps
