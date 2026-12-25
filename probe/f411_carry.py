"""Probe of F411: a wheel on a page that cancels it, right after a wheel on the page before."""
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

N = 8
TALL = "<div style='height:4000px'></div>"
PAGES = {
    "/held-window": TALL + "<script>addEventListener('wheel', e => e.preventDefault(), {passive: false})</script>",
    "/short": "<p>nothing to scroll</p>",
    "/tall": TALL,
}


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
        tag = {"stock": STOCK, "os": sys.platform}
    for before in (None, "short", "tall"):
        out = collections.Counter()
        for _ in range(N):
            time.sleep(2)  # a wheel block of the run before is over
            if before:
                driver.get(base + before)
                ActionChains(driver).scroll_by_amount(0, 200).perform()
            driver.get(base + "held-window")
            ActionChains(driver).scroll_by_amount(0, 200).perform()
            time.sleep(0.8)
            out[str(round(driver.execute_script("return window.scrollY")))] += 1
        print("C " + json.dumps({**tag, "wheel_before_on": before, "scrollY_of_held": dict(out)}), flush=True)
finally:
    driver.quit()
