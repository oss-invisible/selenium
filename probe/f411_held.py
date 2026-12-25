"""Probe of F411, second question: does a page that cancels the wheel get scrolled, and does the wait hold on a busy page.

STOCK=1 runs the same reads with the upstream `selenium` package on the runner's own Firefox, as the reference."""
import collections
import functools
import http.server
import json
import os
import sys
import threading
import time

STOCK = os.environ.get("STOCK") == "1"
if STOCK:
    from selenium import webdriver
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.common.actions.wheel_input import ScrollOrigin
    from selenium.webdriver.common.by import By
    NEW = None
else:
    from invisible_selenium import webdriver
    from invisible_selenium.webdriver.common.action_chains import ActionChains
    from invisible_selenium.webdriver.common.actions.wheel_input import ScrollOrigin
    from invisible_selenium.webdriver.common.by import By
    from invisible_selenium.webdriver.common.actions import _perform
    NEW = hasattr(_perform, "_scroll_end")

N = 10
TALL = "<div style='height:4000px'></div>"
SEEN = ("<script>window.seen = [];addEventListener('wheel', e => seen.push([e.cancelable, e.defaultPrevented,"
        " Math.round(e.deltaY)]), {passive: true})</script>")
BUSY = "<script>(function b(){const t = performance.now(); while (performance.now() - t < 40); requestAnimationFrame(b)})()</script>"
PAGES = {
    "/held-window": TALL + "<script>addEventListener('wheel', e => e.preventDefault(), {passive: false})</script>" + SEEN,
    "/held-element": "<div id=d style='height:4000px'></div><script>d.addEventListener('wheel', e => e.preventDefault())</script>" + SEEN,
    "/busy": TALL + BUSY + SEEN,
    "/tall": TALL + SEEN,
}
WAITS = ("none", "two-frames", "one-second")


class Site(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path not in PAGES:
            return super().do_GET()
        body = ("<!doctype html>" + PAGES[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=sys.argv[1]))
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d/" % server.server_address[1]

if STOCK:
    options = webdriver.FirefoxOptions()
    options.add_argument("-headless")
    options.set_preference("general.smoothScroll", True)  # as a user's Firefox: Marionette turns it off
    driver = webdriver.Firefox(options=options)
else:
    driver = webdriver.Firefox(seed=4271, headless=True, binary_path=os.environ["INVPW_BINARY_PATH"], pin={"screen.dpr": 1.0})
try:
    tag = {"stock": STOCK, "new": NEW, "os": sys.platform, "version": driver.capabilities.get("browserVersion")}
    for case in PAGES:
        for wait in WAITS:
            if os.environ.get("SUITE_ONLY"):
                break
            out = collections.Counter()
            for _ in range(N):
                driver.get(base + case[1:])
                if wait == "two-frames":
                    driver.execute_async_script("const d = arguments[0]; requestAnimationFrame(() => requestAnimationFrame(() => d()))")
                elif wait == "one-second":
                    time.sleep(1)
                ActionChains(driver).scroll_by_amount(0, 200).perform()
                first = driver.execute_script("return window.scrollY")
                time.sleep(0.8)
                last, seen = driver.execute_script("return [window.scrollY, window.seen]")
                out["first=%.0f last=%.0f wheel=%s" % (first, last, json.dumps(seen, separators=(",", ":")))] += 1
            print("H " + json.dumps({**tag, "case": case, "wait": wait, "read": dict(out.most_common(5))}), flush=True)
    # The page and the gesture of the suite's test_can_scroll_from_viewport_with_offset_by_amount: the frame scrolls.
    out = collections.Counter()
    for _ in range(2 * N):
        driver.get(base + "scrolling_tests/frame_with_nested_scrolling_frame.html")
        ActionChains(driver).scroll_from_origin(ScrollOrigin.from_viewport(10, 10), 0, 200).perform()
        driver.switch_to.frame(driver.find_element(By.TAG_NAME, "iframe"))
        first = driver.execute_script("return window.scrollY")
        time.sleep(0.8)
        out["first=%.0f last=%.0f" % (first, driver.execute_script("return window.scrollY"))] += 1
        driver.switch_to.default_content()
    print("SUITE " + json.dumps({**tag, "read": dict(out.most_common(8))}), flush=True)
finally:
    driver.quit()
