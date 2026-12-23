"""The proof of STOCK_ERROR_RACE in hand.py. run.py copies this file into the BiDi tests of the suite, which get a BiDi session.
"""
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.bidi.browsing_context import ReadinessState
from selenium.webdriver.support.ui import WebDriverWait


def test_a_cached_resource_is_not_blocked_and_cannot_be_continued(driver, pages):
    url = pages.url("formPage.html")
    window = driver.current_window_handle
    driver.browsing_context.navigate(context=window, url=url, wait=ReadinessState.COMPLETE)
    refused = []

    seen = []

    def callback(request):
        seen.append((request.url, request._params.get("isBlocked")))
        try:
            request.continue_request()
        except WebDriverException as error:
            refused.append((request.url, request._params.get("isBlocked"), error.msg))

    callback_id = driver.network.add_request_handler("before_request", callback)
    try:
        driver.browsing_context.navigate(context=window, url=url, wait=ReadinessState.COMPLETE)
        try:
            WebDriverWait(driver, 10).until(lambda _: any(
                address.endswith("button.png") and blocked is False and "no such request" in message
                for address, blocked, message in refused))
        except TimeoutException:
            raise AssertionError("seen %r, refused %r" % (seen, refused)) from None
    finally:
        driver.network.remove_request_handler("before_request", callback_id)
