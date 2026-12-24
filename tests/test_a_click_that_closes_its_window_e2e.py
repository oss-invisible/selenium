"""A command that closes its own window returns, as with geckodriver, and the next command finds no window.

Until now it raised, 5 s later, "the page did not handle mouse event": the engine does not answer the event of a window
that went away under it, and nothing ended the wait.
"""
from __future__ import annotations

import http.server
import threading
import time

import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import NoSuchWindowException
from invisible_selenium.webdriver.common.action_chains import ActionChains
from invisible_selenium.webdriver.common.by import By

pytestmark = pytest.mark.e2e


class _Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        handler = self.path.partition("?")[2]
        body = ('<button id=c %s="window.close()">close</button><input id=f onkeydown="window.close()">' % handler if handler
                else "<button id=o onclick=\"window.open('?' + this.dataset.w)\">open</button>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(("<!doctype html>" + body).encode())

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d/" % server.server_port
    server.shutdown()


def _click(driver):
    driver.find_element(By.ID, "c").click()


def _actions(driver):
    ActionChains(driver).click(driver.find_element(By.ID, "c")).perform()


def _keys(driver):
    driver.find_element(By.ID, "f").send_keys("a")


def _script(driver):
    assert driver.execute_script("window.close()") is None


@pytest.mark.parametrize("handler,hand", [("onclick", _click), ("onmouseup", _click), ("onmousedown", _click),
                                          ("onclick", _actions), ("onclick", _keys), ("onclick", _script)],
                         ids=["click", "mouseup", "mousedown", "actions", "send_keys", "script"])
def test_the_command_returns_and_the_window_is_gone(firefox_binary, site, handler, hand):
    driver = webdriver.Firefox(seed=4245, binary_path=firefox_binary, headless=True)
    try:
        driver.get(site)
        main = driver.current_window_handle
        driver.execute_script("document.getElementById('o').dataset.w = arguments[0]", handler)
        driver.find_element(By.ID, "o").click()
        deadline = time.monotonic() + 10
        while len(driver.window_handles) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        driver.switch_to.window([h for h in driver.window_handles if h != main][0])
        hand(driver)
        assert driver.window_handles == [main]
        with pytest.raises(NoSuchWindowException):
            driver.find_element(By.ID, "c")
    finally:
        driver.quit()
