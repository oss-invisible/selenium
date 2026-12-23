"""The page load timeout of a click that navigates, on a real engine.

The first case is the scenario of Selenium's own
`page_load_timeout_tests::test_click_should_timeout`, which geckodriver passes.
"""
from __future__ import annotations

import http.server
import threading

import pytest

from invisible_selenium import webdriver
from invisible_selenium.common import exceptions as exc
from invisible_selenium.webdriver.common.by import By

pytestmark = pytest.mark.e2e

PAGES = {
    "/": b"<!doctype html><title>start</title><body style='height:3000px'>"
         b"<a href='/other' style='position:absolute;top:2500px;left:400px'>go</a>",
    "/other": b"<!doctype html><title>other</title>other",
}


@pytest.fixture(scope="module")
def site():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = PAGES.get(self.path, b"")
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % server.server_port
    server.shutdown()


@pytest.fixture(scope="module")
def driver(firefox_binary):
    d = webdriver.Firefox(seed=4302, binary_path=firefox_binary, headless=True)
    yield d
    d.quit()


def test_a_click_times_out_at_a_limit_shorter_than_the_load(driver, site):
    driver.set_page_load_timeout(30)
    driver.get(site + "/")
    link = driver.find_element(By.TAG_NAME, "a")
    driver.set_page_load_timeout(0.01)
    with pytest.raises(exc.TimeoutException, match="Navigation timed out after 10 ms"):
        link.click()


def test_a_fast_load_is_within_the_limit_however_far_the_pointer_went(driver, site):
    driver.set_page_load_timeout(30)
    driver.get(site + "/")
    link = driver.find_element(By.TAG_NAME, "a")
    driver.set_page_load_timeout(0.5)
    link.click()
    assert driver.title == "other"
