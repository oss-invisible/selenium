"""The proofs of STOCK_RACE and STOCK_ERROR_RACE in hand.py. run.py copies this file beside the tests of the suite, whose fixtures and pages it uses.
"""
import http.server
import threading
import time

import pytest

from selenium.common.exceptions import NoSuchElementException, WebDriverException
from selenium.webdriver.common.bidi.browsing_context import ReadinessState
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class _Late(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(1)
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<!doctype html><p id='close'>late</p>")

    def log_message(self, *args):
        pass


@pytest.fixture
def late_page():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Late)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def test_a_new_window_is_switched_to_before_its_page_has_loaded(driver, pages, late_page):
    pages.load("xhtmlTest.html")
    current = driver.current_window_handle
    handles = driver.window_handles
    link = driver.find_element(By.NAME, "windowThree")
    driver.execute_script("arguments[0].href = arguments[1]", link, late_page)
    link.click()
    WebDriverWait(driver, 3).until(EC.new_window_is_opened(handles))
    driver.switch_to.window(next(handle for handle in driver.window_handles if handle != current))
    try:
        with pytest.raises(NoSuchElementException):
            driver.find_element(By.ID, "close")
    finally:
        WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, "close")))
        driver.close()
        driver.switch_to.window(current)


def test_a_cached_resource_is_not_blocked_and_cannot_be_continued(driver, pages):
    url = pages.url("formPage.html")
    window = driver.current_window_handle
    driver.browsing_context.navigate(context=window, url=url, wait=ReadinessState.COMPLETE)
    refused = []

    def callback(request):
        try:
            request.continue_request()
        except WebDriverException as error:
            refused.append((request.url, request._params.get("isBlocked"), error.msg))

    callback_id = driver.network.add_request_handler("before_request", callback)
    try:
        driver.browsing_context.navigate(context=window, url=url, wait=ReadinessState.COMPLETE)
        WebDriverWait(driver, 10).until(lambda _: any(
            address.endswith("button.png") and blocked is False and "no such request" in message
            for address, blocked, message in refused))
    finally:
        driver.network.remove_request_handler("before_request", callback_id)
