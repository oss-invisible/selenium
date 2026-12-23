"""Pinned scripts are kept by the client and run by `execute_script`."""
import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import JavascriptException
from invisible_selenium.webdriver.remote.script_key import ScriptKey


class _Driver(webdriver.Firefox):
    def __init__(self):
        self.pinned_scripts = {}
        self.ran = []

    def _run_script(self, script, args, *, is_async):
        self.ran.append((script, args))


def test_a_pinned_script_runs_with_its_arguments_until_unpinned():
    driver = _Driver()
    with pytest.warns(DeprecationWarning):
        key = driver.pin_script("return arguments[0]")
        assert driver.get_pinned_scripts() == [key.id]
    driver.execute_script(key, "cheese")
    assert driver.ran == [("return arguments[0]", ("cheese",))]
    with pytest.warns(DeprecationWarning):
        driver.unpin(key)
    with pytest.raises(JavascriptException):
        driver.execute_script(key)
    with pytest.raises(KeyError, match=r"No script with key: ScriptKey\(id=1\) existed in \{\}"):
        driver.unpin(ScriptKey(1))
