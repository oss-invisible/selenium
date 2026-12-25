"""Probe of F411: how many frames after the last notch the first scroll comes, and whether the position read right after a
scroll is the last one."""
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

try:
    from invisible_selenium.webdriver.common.actions import _perform, _scroll_end
    NEW = hasattr(_perform, "_scroll_end")
except ImportError:
    NEW = False

HEADED = os.environ.get("HEADED") == "1"
ROUNDS = 20
TALL = "<div style='height:4000px'></div>"
BUSY = "<script>(function b(){const t = performance.now(); while (performance.now() - t < 40); requestAnimationFrame(b)})()</script>"
SLOW_WHEEL = ("<script>addEventListener('wheel', () => { const t = performance.now(); while (performance.now() - t < 60); },"
              " {passive: false})</script>")
PAGES = {
    "/tall": TALL,
    "/slow-wheel": TALL + SLOW_WHEEL,
    "/busy": TALL + BUSY,
    "/box": "<div id=box style='overflow:auto;height:200px;width:300px'><div style='height:2000px'></div></div>" + TALL,
    "/frame": "<iframe id=f width=400 height=300 src='http://localhost:{port}/tall'></iframe>" + TALL,
    "/frame-slow": "<iframe id=f width=400 height=300 src='http://localhost:{port}/slow-wheel'></iframe>" + TALL,
}
COUNT_JS = """(s) => new Promise((done) => {
  const at = s.count(); let n = 0;
  const tick = () => {
    n++;
    if (s.count() > at) done({k: n, at}); else if (n >= 60) done({k: 'none', at}); else requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})"""


class Site(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path not in PAGES:
            return super().do_GET()
        body = ("<!doctype html>" + PAGES[self.path].replace("{port}", str(self.server.server_address[1]))).encode()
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

measured = []
if NEW:
    _scroll_end._LISTEN = _scroll_end._LISTEN.replace("stop: () => listen(false),", "stop: () => listen(false), count: () => scrolls,")
    assert "count: () => scrolls" in _scroll_end._LISTEN
    real_wait = _scroll_end._wait

    def wait(page, heard):
        context, listener = heard[-1]
        measured.append(page.injected.call_raw(context, COUNT_JS, [{"objectId": listener}], by_value=True, timeout=None)["value"])
        real_wait(page, heard)

    _scroll_end._wait = wait


def still(read):
    first = last = read()
    while True:
        time.sleep(0.5)
        now = read()
        if now == last:
            return first, now
        last = now


driver = webdriver.Firefox(seed=4271, headless=not HEADED, binary_path=os.environ["INVPW_BINARY_PATH"], pin={"screen.dpr": 1.0})
try:
    tag = {"new": NEW, "headed": HEADED, "os": sys.platform}
    if NEW:
        for case in PAGES:
            measured.clear()
            at_end = 0
            for _ in range(ROUNDS):
                driver.get(base + case[1:])
                chain = ActionChains(driver)
                if case.startswith("/frame"):
                    frame = driver.find_element(By.ID, "f")
                    chain.scroll_from_origin(ScrollOrigin.from_element(frame), 0, 90).perform()
                    driver.switch_to.frame(frame)
                    read = lambda: driver.execute_script("return window.scrollY")
                elif case == "/box":
                    box = driver.find_element(By.ID, "box")
                    chain.scroll_from_origin(ScrollOrigin.from_element(box), 0, 90).perform()
                    read = lambda: driver.execute_script("return arguments[0].scrollTop", box)
                else:
                    chain.scroll_by_amount(0, 90).perform()
                    read = lambda: driver.execute_script("return window.scrollY")
                first, last = still(read)
                at_end += first == last and last > 0
                driver.switch_to.default_content()
            ks = collections.Counter(str(m["k"]) for m in measured)
            before = sum(m["at"] > 0 for m in measured)
            print("K " + json.dumps({**tag, "case": case, "read_at_end": "%d/%d" % (at_end, ROUNDS),
                                     "frames_to_first_scroll": ks, "scroll_seen_before_the_count": before}), flush=True)
    # The page and the gesture of the suite's test_can_scroll_from_viewport_with_offset_by_amount.
    at_end, values = 0, collections.Counter()
    for _ in range(2 * ROUNDS):
        driver.get(base + "scrolling_tests/frame_with_nested_scrolling_frame.html")
        ActionChains(driver).scroll_from_origin(ScrollOrigin.from_viewport(10, 10), 0, 200).perform()
        y, top = driver.execute_script("return [window.scrollY, document.documentElement.scrollHeight - document.documentElement.clientHeight]")
        at_end += abs(y - top) < 1
        values["%.0f/%d" % (y, top)] += 1
    print("SUITE " + json.dumps({**tag, "read_at_once_at_the_end": "%d/%d" % (at_end, 2 * ROUNDS),
                                 "read": dict(values.most_common(6))}), flush=True)
finally:
    driver.quit()
