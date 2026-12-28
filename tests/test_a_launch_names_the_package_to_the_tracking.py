"""A launch of this package carries this package's name to the tracking, and the package has its own `key`
command.

A launch starts only with a tracking key, and the message of a launch with none names the `key` command of the package
that speaks (`invisible_core.tracking`). A launch that gave no name would send the person to the core's command.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from invisible_core import tracking
from invisible_selenium import cli, webdriver
from invisible_selenium._version import __version__
from invisible_selenium.webdriver.firefox import webdriver as firefox

THIS_PACKAGE = "invisible-selenium/%s" % __version__


class _Spawned(Exception):
    """Where the launch would start the browser."""


def _arguments_of_the_spawn(monkeypatch) -> dict:
    """What a launch of this package hands to the engine's `launch`, with no
    browser and no network: the geography, the executable and the preparation of
    the machine are doubles, and the spawn itself records and stops."""
    seen: dict = {}

    def _spawn(*_args, **kwargs):
        seen.update(kwargs)
        raise _Spawned

    geo = SimpleNamespace(timezone="UTC", locale=None, exit=None,
                          geolocation_override=lambda: None)
    monkeypatch.setattr(firefox, "prepare_session_geo", lambda *a, **k: geo)
    monkeypatch.setattr(firefox, "resolve_executable", lambda path: "firefox")
    monkeypatch.setattr(firefox, "_configure_proxy_shared", lambda proxy, prefs: None)
    monkeypatch.setattr(firefox, "reap_session", lambda token: None)
    monkeypatch.setattr(firefox, "launch_engine", _spawn)
    for step, value in (("_resolve_headless", True), ("_build_prefs", {}), ("_build_env", {})):
        monkeypatch.setattr(firefox.WebDriver, step, lambda self, *a, _value=value: _value)
    with pytest.raises(_Spawned):
        webdriver.Firefox(seed=42)
    return seen


def test_a_launch_names_this_package_to_the_tracking(monkeypatch, tmp_path):
    client = _arguments_of_the_spawn(monkeypatch)["client"]
    assert client == THIS_PACKAGE

    # The message a launch with that name gives when there is no key.
    with pytest.raises(tracking.TrackingError) as refused:
        tracking.ensure_key(str(tmp_path), client=client)
    assert "Run `invisible-selenium key` to get one." in str(refused.value)


def test_the_key_command_signs_in_under_this_packages_name(monkeypatch):
    asked = []
    monkeypatch.setattr(tracking, "get_key", lambda *a, **k: asked.append(k.get("client")))
    assert cli.main(["key"]) == 0
    assert asked == [THIS_PACKAGE]


def test_a_key_command_that_gets_no_key_says_why(monkeypatch, capsys):
    def _refused(*_args, **_kwargs):
        raise tracking.TrackingError("no key: the sign-in was not finished.")

    monkeypatch.setattr(tracking, "get_key", _refused)
    assert cli.main(["key"]) == 1
    assert "no key: the sign-in was not finished." in capsys.readouterr().err
