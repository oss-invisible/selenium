"""What Selenium has and this browser does not is refused by name."""
import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import UnknownMethodException
from invisible_selenium.webdriver.common.print_page_options import PrintOptions
from invisible_selenium.webdriver.firefox.firefox_profile import FirefoxProfile


class _Driver(webdriver.Firefox):
    def __init__(self):
        pass


@pytest.mark.parametrize("call, name", [
    (lambda d: d.script, "driver.script"),
    (lambda d: d.browsing_context, "driver.browsing_context"),
    (lambda d: d.input, "driver.input"),
    (lambda d: d.request, "driver.request"),
    (lambda d: d.add_virtual_authenticator(None), "add_virtual_authenticator"),
    (lambda d: d.add_credential(None), "add_credential"),
    (lambda d: d.print_page(), "print_page"),
    (lambda d: PrintOptions(), "PrintOptions"),
    (lambda d: FirefoxProfile(), "FirefoxProfile"),
    (lambda d: setattr(webdriver.FirefoxOptions(), "profile", "x"), "FirefoxProfile"),
])
def test_what_is_not_offered_is_refused_by_name(call, name):
    with pytest.raises(UnknownMethodException, match=name + " is not supported"):
        call(_Driver())
