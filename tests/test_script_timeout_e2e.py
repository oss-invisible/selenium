"""The script timeout is counted in the page, where Marionette counts it, and the
page neither sees nor moves the timer.
"""
from __future__ import annotations

import http.server
import threading

import pytest

pytestmark = pytest.mark.e2e

# The page replaces every name a timer in it could be built from, and counts
# what reaches its replacements.
PAGE = b"""<!doctype html><html><head><title>timers</title><script>
window.seen = 0;
const count = (f) => function () { window.seen++; return f.apply(this, arguments); };
window.setTimeout = count(window.setTimeout);
AbortSignal.timeout = count(AbortSignal.timeout);
EventTarget.prototype.addEventListener = count(EventTarget.prototype.addEventListener);
Promise.race = count(Promise.race);
Promise.prototype.then = count(Promise.prototype.then);
window.Error = count(window.Error);
</script></head><body>x</body></html>"""

#: The next number of the window's timer ids (the standard `setTimeout`, which
#: is what the caller's world resolves whatever the page put there).
NEXT_ID = "return setTimeout(() => {});"


@pytest.fixture(scope="module")
def site():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(PAGE)))
            self.end_headers()
            self.wfile.write(PAGE)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d/" % srv.server_address[1]
    srv.shutdown()


@pytest.fixture(scope="module")
def driver(firefox_binary):
    from invisible_selenium import webdriver
    d = webdriver.Firefox(seed=4247, binary_path=firefox_binary, headless=True)
    yield d
    d.quit()


def test_a_callback_after_the_timeout_raises_and_names_it(driver, site):
    from invisible_selenium.common.exceptions import TimeoutException
    driver.get(site)
    driver.set_script_timeout(0.5)
    with pytest.raises(TimeoutException, match="Timed out after 500 ms"):
        driver.execute_async_script(
            "setTimeout(arguments[arguments.length - 1], 1500);")


def test_a_value_wins_over_a_timeout_of_zero(driver, site):
    driver.get(site)
    driver.set_script_timeout(0)
    assert driver.execute_script("return 1") == 1


def test_the_page_neither_sees_the_timer_nor_loses_a_timer_number(driver, site):
    driver.get(site)
    driver.set_script_timeout(30)
    before = driver.execute_script(NEXT_ID)
    seen = driver.execute_script("return window.seen")
    assert driver.execute_async_script("arguments[arguments.length - 1](2)") == 2
    assert driver.execute_script("return window.seen") == seen
    assert driver.execute_script(NEXT_ID) == before + 1
