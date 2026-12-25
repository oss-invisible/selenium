"""Probe of F411: the longest run of frames with no scroll between two scrolls, and between a scroll and its scrollend."""
import collections
import functools
import http.server
import json
import os
import sys
import threading
import time

from invisible_selenium import webdriver
from invisible_selenium.webdriver.common.action_chains import ActionChains
from invisible_selenium.webdriver.common.actions.wheel_input import ScrollOrigin
from invisible_selenium.webdriver.common.by import By

N = int(os.environ.get("N", "10"))
TALL = "<div style='height:6000px'></div>"
PAGES = {
    "/tall": TALL,
    "/far": "<div style='height:3000px'></div><p id=far>far</p><div style='height:3000px'></div>",
    "/box": "<div id=box style='overflow:auto;height:200px;width:300px'><div style='height:6000px'></div></div>",
    "/busy": TALL + "<script>(function b(){const t = performance.now(); while (performance.now() - t < 40); requestAnimationFrame(b)})()</script>",
    "/slow": TALL + "<script>addEventListener('wheel', () => {const t = performance.now(); while (performance.now() - t < 100);}, {passive: false})</script>",
}
WATCH = """const g = window.G = {n: 0, last: null, between: 0, toEnd: 0, scrolls: 0, ends: 0};
(function f() { g.n++; requestAnimationFrame(f) })();
addEventListener('scroll', () => { if (g.last !== null) g.between = Math.max(g.between, g.n - g.last); g.last = g.n; g.scrolls++ }, true);
addEventListener('scrollend', () => { if (g.last !== null) g.toEnd = Math.max(g.toEnd, g.n - g.last); g.last = null; g.ends++ }, true);"""
CASES = [("/tall", "by", 30), ("/tall", "by", 300), ("/tall", "by", 4000), ("/far", "to", 0), ("/box", "origin", 600),
         ("/box", "origin", 4000), ("/busy", "by", 600), ("/slow", "by", 600), ("suite", "viewport", 200)]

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

headed = os.environ.get("HEADED") == "1"
driver = webdriver.Firefox(seed=4271, headless=not headed, binary_path=os.environ["INVPW_BINARY_PATH"], pin={"screen.dpr": 1.0})
try:
    for path, how, dy in CASES:
        between = to_end = unended = still = 0
        for _ in range(N):
            if path == "suite":
                driver.get(base + "scrolling_tests/frame_with_nested_scrolling_frame.html")
                frame = driver.find_element(By.TAG_NAME, "iframe")
                driver.switch_to.frame(frame)
                driver.execute_script(WATCH)
                driver.switch_to.default_content()
            else:
                driver.get(base + path[1:])
                driver.execute_script(WATCH)
            chain = ActionChains(driver)
            if how == "by":
                chain.scroll_by_amount(0, dy)
            elif how == "to":
                chain.scroll_to_element(driver.find_element(By.ID, "far"))
            elif how == "origin":
                chain.scroll_from_origin(ScrollOrigin.from_element(driver.find_element(By.ID, "box")), 0, dy)
            else:
                chain.scroll_from_origin(ScrollOrigin.from_viewport(10, 10), 0, dy)
            chain.perform()
            time.sleep(1.5)
            if path == "suite":
                driver.switch_to.frame(driver.find_element(By.TAG_NAME, "iframe"))
            g = driver.execute_script("return window.G")
            between, to_end = max(between, g["between"]), max(to_end, g["toEnd"])
            if g["scrolls"] and g["last"] is not None:
                unended += 1
        print("G " + json.dumps({"os": sys.platform, "headed": headed, "case": path, "how": how, "dy": dy,
                                 "between": between, "toEnd": to_end, "unended": unended}), flush=True)
finally:
    driver.quit()
